#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

import copy
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from threading import Thread
import unittest

from local_update_service import (
    EDGE_INSTALL_PATH, EDGE_UPGRADE_PATH, UPDATE_PATH, handler_for, response_for, validate_catalog
)


def catalog():
    return validate_catalog({
        "releases": {
            "4.3.1.9": {
                "updateAvailable": False, "latestVersion": "4.3.1.9",
                "upgradeInstructionsUrl": "", "currentVersionReleaseNotesUrl": "",
                "latestVersionReleaseNotesUrl": "",
            },
            "fixture-old": {
                "updateAvailable": True, "latestVersion": "fixture-new",
                "upgradeInstructionsUrl": "https://release.example.invalid/fixture",
                "currentVersionReleaseNotesUrl": "", "latestVersionReleaseNotesUrl": "",
            },
        },
        "edgeInstallMappings": {"fixture-old": "fixture-edge-1"},
        "edgeUpgradeMappings": {
            "fixture-old": {"fixture-edge-1": {"requiresUpdateDb": True, "nextEdgeVersion": "fixture-edge-2"}},
        },
    })


class ReleaseServiceTest(unittest.TestCase):
    def test_default_catalog_does_not_advertise_unapproved_update(self):
        payload = {"version": "4.3.1.9", "instanceId": "synthetic-identifier", "platform": "test"}
        status, _, result = response_for(catalog(), UPDATE_PATH, payload)
        self.assertEqual(200, status)
        self.assertFalse(result["updateAvailable"])
        self.assertEqual("4.3.1.9", result["currentVersion"])
        self.assertNotIn("instanceId", result)
        self.assertNotIn("synthetic-identifier", str(result))
        self.assertNotIn("platform", result)

    def test_unknown_version_and_missing_edge_mappings(self):
        status, _, result = response_for(catalog(), UPDATE_PATH, {"version": "unknown"})
        self.assertEqual(200, status)
        self.assertFalse(result["updateAvailable"])
        self.assertEqual(204, response_for(catalog(), EDGE_INSTALL_PATH, {"version": "unknown"})[0])
        self.assertEqual(204, response_for(catalog(), EDGE_UPGRADE_PATH, {"version": "unknown"})[0])

    def test_explicit_release_and_edge_mappings(self):
        request = {"version": "fixture-old"}
        self.assertTrue(response_for(catalog(), UPDATE_PATH, request)[2]["updateAvailable"])
        self.assertEqual("fixture-edge-1", response_for(catalog(), EDGE_INSTALL_PATH, request)[2])
        mapped = response_for(catalog(), EDGE_UPGRADE_PATH, request)[2]
        self.assertEqual("fixture-edge-2", mapped["edgeVersions"]["fixture-edge-1"]["nextEdgeVersion"])

    def test_invalid_catalog_and_request(self):
        bad = copy.deepcopy(catalog())
        bad["releases"]["fixture-old"]["upgradeInstructionsUrl"] = ""
        with self.assertRaises(ValueError):
            validate_catalog(bad)
        self.assertEqual(400, response_for(catalog(), UPDATE_PATH, {"version": 42})[0])
        self.assertEqual(404, response_for(catalog(), "/other", {"version": "4.3.1.9"})[0])

    def test_real_http_loopback_contract(self):
        # Bind only loopback with a disposable port; no internet or production service.
        with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(catalog())) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for path, version, expected in (
                    (UPDATE_PATH, "4.3.1.9", 200),
                    (EDGE_INSTALL_PATH, "fixture-old", 200),
                    (EDGE_UPGRADE_PATH, "fixture-old", 200),
                    (EDGE_INSTALL_PATH, "unknown", 204),
                ):
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        conn.request("POST", path, json.dumps({"version": version}),
                                     {"Content-Type": "application/json"})
                        response = conn.getresponse()
                        self.assertEqual(expected, response.status)
                        body = response.read()
                        if expected == 204:
                            self.assertEqual(b"", body)
                        elif path == EDGE_INSTALL_PATH:
                            self.assertEqual(b"fixture-edge-1", body)
                        else:
                            self.assertIsInstance(json.loads(body), dict)
                    finally:
                        conn.close()
            finally:
                server.shutdown()
                thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
