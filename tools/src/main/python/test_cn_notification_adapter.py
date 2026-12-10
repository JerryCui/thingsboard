#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

import base64
import hashlib
import hmac
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest

from cn_notification_adapter import (
    Adapter, DeliveryLedger, WrongTenant, InvalidEvent, classify, endpoint_ok, handler_for, payload_for, send_json
)


FEISHU = "https://open.feishu.cn/open-apis/bot/v2/hook/synthetic-fixture"
WECOM = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=synthetic-fixture"
TOKEN = "synthetic-local-test-token-only"


def event(event_id="fixture-1", tenant="tenant-a", message="合成告警内容"):
    return {"eventId": event_id, "tenantId": tenant, "title": "测试告警", "message": message}


class NotificationAdapterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "ledger.sqlite"
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def adapter(self, provider="feishu", response=(200, {"code": 0})):
        def mock_transport(url, payload):
            self.calls.append((url, payload))
            return response
        return Adapter(provider, FEISHU if provider == "feishu" else WECOM,
                       "synthetic-secret", "tenant-a", DeliveryLedger(self.path),
                       transport=mock_transport, clock=lambda: 1700000000)

    def test_feishu_signed_payload(self):
        adapter = self.adapter()
        result = adapter.dispatch(event())
        self.assertEqual("accepted", result["state"])
        body = self.calls[0][1]
        expected = base64.b64encode(hmac.new(b"1700000000\nsynthetic-secret", b"", hashlib.sha256).digest()).decode()
        self.assertEqual(expected, body["sign"])
        self.assertEqual("1700000000", body["timestamp"])
        self.assertEqual("text", body["msg_type"])
        self.assertEqual("测试告警\n合成告警内容", body["content"]["text"])
        self.assertNotIn("tenantId", body)

    def test_wecom_text_payload(self):
        result = self.adapter("wecom", (200, {"errcode": 0})).dispatch(event(message="<at user_id='all'>不生成提及</at>"))
        self.assertEqual("accepted", result["state"])
        body = self.calls[0][1]
        self.assertEqual("text", body["msgtype"])
        self.assertNotIn("<at", body["text"]["content"])
        self.assertNotIn("mentioned_list", body["text"])

    def test_duplicate_survives_reopen_and_conflicting_content_is_rejected(self):
        self.assertFalse(self.adapter().dispatch(event())["duplicate"])
        self.assertTrue(self.adapter().dispatch(event())["duplicate"])
        self.assertEqual("conflict", self.adapter().dispatch(event(message="changed"))["state"])
        self.assertEqual(1, len(self.calls))

    def test_unknown_and_rejected_do_not_automatically_resend(self):
        a = self.adapter(response=(None, None))
        self.assertEqual("unknown", a.dispatch(event("unknown"))["state"])
        self.assertEqual("unknown", self.adapter().dispatch(event("unknown"))["state"])
        b = self.adapter(response=(200, {"code": 19021}))
        self.assertEqual("rejected", b.dispatch(event("rejected"))["state"])
        self.assertEqual("rejected", self.adapter().dispatch(event("rejected"))["state"])
        self.assertEqual(2, len(self.calls))

    def test_validate_tenant_event_and_approved_endpoint(self):
        with self.assertRaises(WrongTenant):
            self.adapter().dispatch(event(tenant="tenant-b"))
        with self.assertRaises(InvalidEvent):
            self.adapter().dispatch(event(message="长" * 1000))
        self.assertTrue(endpoint_ok("feishu", FEISHU))
        self.assertTrue(endpoint_ok("wecom", WECOM))
        self.assertFalse(endpoint_ok("wecom", "https://example.invalid/cgi-bin/webhook/send?key=fixture"))
        self.assertFalse(endpoint_ok("feishu", "https://open.feishu.cn.example.invalid/open-apis/bot/v2/hook/fixture"))
        self.assertEqual([], self.calls)

    def test_http_preflight_auth_tenant_and_receipt(self):
        adapter = self.adapter()
        with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(adapter, TOKEN)) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def post(payload, token):
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        conn.request("POST", "/v1/events", json.dumps(payload),
                                     {"Content-Type":"application/json", "Authorization":"Bearer "+token})
                        r = conn.getresponse()
                        return r.status, json.loads(r.read())
                    finally:
                        conn.close()
                self.assertEqual(401, post(event(), "wrong")[0])
                self.assertEqual(403, post(event(tenant="tenant-b"), TOKEN)[0])
                code, first = post(event(), TOKEN)
                self.assertEqual(200, code)
                self.assertEqual("accepted", first["state"])
                code, duplicate = post(event(), TOKEN)
                self.assertEqual(200, code)
                self.assertTrue(duplicate["duplicate"])
                self.assertEqual(1, len(self.calls))
            finally:
                server.shutdown()
                thread.join(timeout=5)

    def test_interrupted_delivery_does_not_resend(self):
        a = self.adapter()
        text = "测试告警\n合成告警内容"
        key = hashlib.sha256(("feishu\0tenant-a\0" + text).encode()).hexdigest()
        self.assertIsNone(a.ledger.reserve("fixture-1", key))
        self.assertEqual("unknown", self.adapter().dispatch(event())["state"])
        self.assertEqual(0, len(self.calls))

    def test_loopback_transport_does_not_follow_redirect(self):
        requests = []
        class MockHandler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass
            def do_POST(self):
                requests.append(self.path)
                self.rfile.read(int(self.headers["Content-Length"]))
                if self.path == "/first":
                    self.send_response(302)
                    self.send_header("Location", "/second")
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"code":0}')
        with ThreadingHTTPServer(("127.0.0.1", 0), MockHandler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                status, _ = send_json("http://127.0.0.1:" + str(server.server_port) + "/first", {"fixture":True})
                self.assertEqual(302, status)
                self.assertEqual(["/first"], requests)
            finally:
                server.shutdown()
                thread.join(timeout=5)

    def test_receipts_require_provider_success_code(self):
        self.assertEqual(("unknown", None), classify("feishu", 200, {}))
        self.assertEqual(("unknown", None), classify("wecom", 503, None))
        self.assertEqual(("rejected", 400), classify("wecom", 400, None))
        self.assertEqual(("accepted", 0), classify("wecom", 200, {"errcode": 0}))


if __name__ == "__main__":
    unittest.main()
