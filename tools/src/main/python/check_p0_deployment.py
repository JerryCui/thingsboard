#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Preflight for the reviewed single-node CE deployment; never prints secret values."""
import argparse
import base64
import binascii
import os
import sys
from urllib.parse import urlsplit


def https_location(value, origin_only=False):
    try:
        url = urlsplit(value)
        valid = (url.scheme == "https" and bool(url.hostname)
                 and url.username is None and url.password is None
                 and not url.query and not url.fragment and "*" not in value
                 and not any(c.isspace() for c in value))
        # Accessing port also validates its syntax.
        _ = url.port
        return valid and (not origin_only or url.path == "")
    except ValueError:
        return False


def validate(env, tls_mode, fresh_install, accept_in_memory_risk=False):
    issues = []
    notices = []

    for key, expected in (
        ("TB_SERVICE_TYPE", "monolith"),
        ("DATABASE_TS_TYPE", "sql"),
        ("DATABASE_TS_LATEST_TYPE", "sql"),
    ):
        if env.get(key) != expected:
            issues.append(f"{key}: explicitly set the selected standalone baseline value ({expected}).")

    queue = env.get("TB_QUEUE_TYPE")
    if queue not in ("in-memory", "kafka"):
        issues.append("TB_QUEUE_TYPE: explicitly select in-memory or kafka.")
    elif queue == "in-memory":
        if not accept_in_memory_risk:
            issues.append("TB_QUEUE_TYPE: in-memory requires a documented, accepted data-loss/recovery policy.")
        else:
            notices.append("In-memory queue is not proof of crash durability; validate the agreed recovery policy.")

    if not env.get("SPRING_DATASOURCE_URL", "").startswith("jdbc:postgresql://"):
        issues.append("SPRING_DATASOURCE_URL: explicitly configure the PostgreSQL JDBC destination.")
    if not env.get("SPRING_DATASOURCE_USERNAME", "").strip():
        issues.append("SPRING_DATASOURCE_USERNAME: set the designated database account.")
    password = env.get("SPRING_DATASOURCE_PASSWORD", "")
    if len(password) < 16 or not password.strip() or password.lower() in ("postgres", "password", "changeme", "changeit") or (password.startswith("<") and password.endswith(">")):
        issues.append("SPRING_DATASOURCE_PASSWORD: supply a non-placeholder secret of at least 16 characters.")

    if "TB_CORS_ALLOWED_ORIGIN_PATTERNS" not in env:
        issues.append("TB_CORS_ALLOWED_ORIGIN_PATTERNS: explicitly choose allowed HTTPS origins or same-origin only.")
    elif env["TB_CORS_ALLOWED_ORIGIN_PATTERNS"]:
        origins = env["TB_CORS_ALLOWED_ORIGIN_PATTERNS"].split(",")
        if not all(https_location(origin.strip(), origin_only=True) for origin in origins):
            issues.append("TB_CORS_ALLOWED_ORIGIN_PATTERNS: use exact HTTPS origins, not wildcard or malformed values.")
    if env.get("TB_CORS_ALLOW_CREDENTIALS") not in ("true", "false"):
        issues.append("TB_CORS_ALLOW_CREDENTIALS: explicitly choose true or false.")

    if tls_mode == "direct":
        if env.get("SSL_ENABLED") != "true":
            issues.append("SSL_ENABLED: enable application TLS for direct HTTPS.")
    elif tls_mode == "proxy":
        notices.append("Verify trusted reverse-proxy TLS, private backend access and external port exposure in the deployment.")
    else:
        issues.append("Specify direct or proxy TLS mode.")

    if fresh_install:
        key = env.get("JWT_TOKEN_SIGNING_KEY", "")
        try:
            valid = len(base64.b64decode(key, validate=True)) >= 64
        except (ValueError, binascii.Error):
            valid = False
        if not valid:
            issues.append("JWT_TOKEN_SIGNING_KEY: provide a securely generated Base64 key containing at least 512 bits for fresh install.")
    else:
        notices.append("For an existing database, verify active persisted JWT settings in the supported administration interface.")

    updates = env.get("UPDATES_ENABLED")
    if updates not in ("true", "false"):
        issues.append("UPDATES_ENABLED: explicitly choose whether release checks run.")
    elif updates == "true":
        url = env.get("UPDATES_BASE_URL", "")
        if not https_location(url):
            issues.append("UPDATES_BASE_URL: explicitly supply the approved HTTPS update service.")
        else:
            if urlsplit(url).hostname == "updates.thingsboard.io":
                issues.append("UPDATES_BASE_URL: this domestic profile requires the approved self-hosted update service.")
            if urlsplit(url).hostname.endswith(".invalid"):
                issues.append("UPDATES_BASE_URL: replace the example domain with the approved real service.")

    if env.get("COMMUNITY_GRANT_ENABLED") not in ("true", "false"):
        issues.append("COMMUNITY_GRANT_ENABLED: explicitly choose the optional CE enrollment flow setting.")
    notices.append("Check actual egress, certificate validity, device credentials, data retention, backup restoration and access controls separately.")
    return issues, notices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tls-mode", required=True, choices=("direct", "proxy"))
    install_type = parser.add_mutually_exclusive_group(required=True)
    install_type.add_argument("--fresh-install", action="store_true")
    install_type.add_argument("--existing-install", action="store_true")
    parser.add_argument("--accept-in-memory-risk", action="store_true",
                        help="use only after the project's recovery/data-loss policy accepts in-memory")
    args = parser.parse_args()
    issues, notices = validate(os.environ, args.tls_mode, args.fresh_install, args.accept_in_memory_risk)
    for issue in issues:
        print("FAIL:", issue)
    for notice in notices:
        print("CHECK:", notice)
    if issues:
        return 1
    print("Selected configuration checks passed; actual deployment acceptance remains required.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
