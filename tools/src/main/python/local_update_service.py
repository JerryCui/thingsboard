#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Minimal self-hosted release-metadata service for the reviewed CE client.

Use it behind a trusted HTTPS reverse proxy. It does not validate licenses,
download updates, contact upstream services or retain client instance identifiers.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

MAX_REQUEST_BYTES = 4096
UPDATE_PATH = "/api/v2/thingsboard/updates"
EDGE_INSTALL_PATH = "/api/v1/edge/installMapping"
EDGE_UPGRADE_PATH = "/api/v1/edge/upgradeMapping"
URL_FIELDS = ("upgradeInstructionsUrl", "currentVersionReleaseNotesUrl",
              "latestVersionReleaseNotesUrl")


def valid_version(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._+\x2d]{1,128}", value) is not None


def valid_url(value):
    if not isinstance(value, str):
        return False
    if not value:
        return True
    try:
        url = urlsplit(value)
        _ = url.port
        return (url.scheme == "https" and bool(url.hostname) and not url.username and not url.password
                and not any(character.isspace() for character in value))
    except ValueError:
        return False


def validate_catalog(catalog):
    if not isinstance(catalog, dict):
        raise ValueError("release catalog must be an object")
    releases = catalog.get("releases")
    installs = catalog.get("edgeInstallMappings")
    upgrades = catalog.get("edgeUpgradeMappings")
    if not all(isinstance(section, dict) for section in (releases, installs, upgrades)):
        raise ValueError("release and Edge mapping sections must be objects")
    for version, item in releases.items():
        if not valid_version(version) or not isinstance(item, dict):
            raise ValueError("invalid release record")
        latest = item.get("latestVersion")
        available = item.get("updateAvailable")
        if not valid_version(latest) or type(available) is not bool:
            raise ValueError("release record requires explicit latestVersion and updateAvailable")
        if available != (latest != version):
            raise ValueError("an advertised release must differ from the current version")
        if not all(valid_url(item.get(field)) for field in URL_FIELDS):
            raise ValueError("release links must be HTTPS or empty")
        if available and not item["upgradeInstructionsUrl"]:
            raise ValueError("an advertised upgrade requires approved instructions")
    for version, edge in installs.items():
        if not valid_version(version) or not valid_version(edge):
            raise ValueError("invalid Edge installation mapping")
    for version, mappings in upgrades.items():
        if not valid_version(version) or not isinstance(mappings, dict):
            raise ValueError("invalid Edge upgrade mapping")
        for edge, next_step in mappings.items():
            if (not valid_version(edge) or not isinstance(next_step, dict)
                    or not valid_version(next_step.get("nextEdgeVersion"))
                    or type(next_step.get("requiresUpdateDb")) is not bool):
                raise ValueError("invalid Edge upgrade step")
    return catalog


def response_for(catalog, path, request):
    if path not in (UPDATE_PATH, EDGE_INSTALL_PATH, EDGE_UPGRADE_PATH):
        return 404, "application/json", {"error": "unknown endpoint"}
    if not isinstance(request, dict) or not valid_version(request.get("version")):
        return 400, "application/json", {"error": "invalid version request"}
    # Do not store, echo or transmit instanceId, platform or other request fields.
    version = request["version"]
    if path == UPDATE_PATH:
        item = catalog["releases"].get(version)
        response = {"updateAvailable": False, "currentVersion": version, "latestVersion": version,
                    **{field: "" for field in URL_FIELDS}}
        if item is not None:
            response.update({field: item[field] for field in ("updateAvailable", "latestVersion", *URL_FIELDS)})
        return 200, "application/json", response
    if path == EDGE_INSTALL_PATH:
        mapped = catalog["edgeInstallMappings"].get(version)
        return (200, "text/plain", mapped) if mapped is not None else (204, "text/plain", None)
    mapped = catalog["edgeUpgradeMappings"].get(version)
    return (200, "application/json", {"edgeVersions": mapped}) if mapped is not None else (204, "application/json", None)


def handler_for(catalog):
    class ReleaseHandler(BaseHTTPRequestHandler):
        server_version = "TBReleaseMetadata"
        sys_version = ""

        def setup(self):
            self.request.settimeout(5)
            super().setup()

        def log_message(self, *_args):
            # No request bodies or client identifiers are recorded.
            pass

        def reply(self, status, content_type, body):
            payload = (b"" if body is None else
                       json.dumps(body, ensure_ascii=False).encode("utf-8") if content_type == "application/json" else
                       body.encode("utf-8"))
            self.send_response(status)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if payload:
                self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/healthz":
                self.reply(200, "application/json", {"status": "ok"})
            else:
                self.reply(404, "application/json", {"error": "unknown endpoint"})

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self.reply(400, "application/json", {"error": "invalid content length"})
                return
            if length <= 0:
                self.reply(400, "application/json", {"error": "empty request"})
                return
            if length > MAX_REQUEST_BYTES:
                self.reply(413, "application/json", {"error": "request too large"})
                return
            try:
                request = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeError, TimeoutError):
                self.reply(400, "application/json", {"error": "invalid JSON"})
                return
            self.reply(*response_for(catalog, self.path, request))

    return ReleaseHandler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8089)
    args = parser.parse_args()
    catalog = validate_catalog(json.loads(args.catalog.read_text(encoding="utf-8")))
    with ThreadingHTTPServer((args.host, args.port), handler_for(catalog)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
