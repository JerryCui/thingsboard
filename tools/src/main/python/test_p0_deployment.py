#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

import base64
import unittest

from check_p0_deployment import validate


class DeploymentPreflightTest(unittest.TestCase):
    def fixture(self):
        # Synthetic values only; never a production secret or a live endpoint.
        return {
            "TB_SERVICE_TYPE": "monolith",
            "DATABASE_TS_TYPE": "sql",
            "DATABASE_TS_LATEST_TYPE": "sql",
            "TB_QUEUE_TYPE": "kafka",
            "SPRING_DATASOURCE_URL": "jdbc:postgresql://db/thingsboard",
            "SPRING_DATASOURCE_USERNAME": "fixture_app",
            "SPRING_DATASOURCE_PASSWORD": "synthetic-only-password",
            "TB_CORS_ALLOWED_ORIGIN_PATTERNS": "https://portal.example",
            "TB_CORS_ALLOW_CREDENTIALS": "false",
            "SSL_ENABLED": "true",
            "JWT_TOKEN_SIGNING_KEY": base64.b64encode(bytes(range(64))).decode(),
            "UPDATES_ENABLED": "false",
            "COMMUNITY_GRANT_ENABLED": "false",
        }

    def test_selected_configuration(self):
        issues, _ = validate(self.fixture(), "direct", True)
        self.assertEqual([], issues)

    def test_rejects_unreviewed_configuration_and_does_not_print_values(self):
        env = self.fixture()
        sample_secret = "short-fixture"
        env["SPRING_DATASOURCE_PASSWORD"] = sample_secret
        env["TB_CORS_ALLOWED_ORIGIN_PATTERNS"] = "*"
        env["JWT_TOKEN_SIGNING_KEY"] = "not-base64"
        env["UPDATES_ENABLED"] = "true"
        env["UPDATES_BASE_URL"] = "https://updates.example.invalid"
        env["SSL_ENABLED"] = "false"
        issues, notices = validate(env, "direct", True)
        for key in ("SPRING_DATASOURCE_PASSWORD", "TB_CORS_ALLOWED_ORIGIN_PATTERNS",
                    "JWT_TOKEN_SIGNING_KEY", "UPDATES_BASE_URL", "SSL_ENABLED"):
            self.assertTrue(any(key in issue for issue in issues))
        self.assertNotIn(sample_secret, str(issues + notices))

    def test_explicit_in_memory_policy_and_proxy_followup(self):
        env = self.fixture()
        env["TB_QUEUE_TYPE"] = "in-memory"
        issues, _ = validate(env, "proxy", False)
        self.assertTrue(any("TB_QUEUE_TYPE" in item for item in issues))
        issues, notices = validate(env, "proxy", False, accept_in_memory_risk=True)
        self.assertEqual([], issues)
        self.assertTrue(any("reverse-proxy" in item for item in notices))
        self.assertTrue(any("persisted JWT" in item for item in notices))

    def test_explicit_approved_update_server(self):
        env = self.fixture()
        env["UPDATES_ENABLED"] = "true"
        env["UPDATES_BASE_URL"] = "https://updates.example/api"
        issues, _ = validate(env, "direct", True)
        self.assertEqual([], issues)


if __name__ == "__main__":
    unittest.main()
