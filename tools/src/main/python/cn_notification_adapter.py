#
# SPDX-FileCopyrightText: Copyright The Thingsboard Authors
# SPDX-License-Identifier: Apache-2.0
#

"""Optional, single-route domestic group notification adapter for TB REST rules."""
import argparse
import base64
from contextlib import closing
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_REQUEST = 8192


class InvalidEvent(ValueError):
    pass


class WrongTenant(InvalidEvent):
    pass


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value) is not None


def endpoint_ok(provider, endpoint):
    try:
        url = urlsplit(endpoint)
        if (url.scheme != "https" or url.username or url.password or url.fragment
                or url.port not in (None, 443)):
            return False
        if provider == "feishu":
            return (url.hostname == "open.feishu.cn" and not url.query
                    and re.fullmatch(r"/open-apis/bot/v2/hook/[A-Za-z0-9_-]+", url.path) is not None)
        if provider == "wecom":
            q = parse_qs(url.query, strict_parsing=True, keep_blank_values=True)
            return (url.hostname == "qyapi.weixin.qq.com" and url.path == "/cgi-bin/webhook/send"
                    and set(q) == {"key"} and len(q["key"]) == 1 and bool(q["key"][0]))
        return False
    except ValueError:
        return False


def event_text(event, tenant):
    if not isinstance(event, dict) or not identifier(event.get("eventId")):
        raise InvalidEvent("invalid event identifier")
    if event.get("tenantId") != tenant:
        raise WrongTenant("route does not belong to this tenant")
    title, message = event.get("title"), event.get("message")
    if not isinstance(title, str) or not title.strip() or not isinstance(message, str):
        raise InvalidEvent("title and message are required")
    # Group messages are plain text, without generated mention tags or recipient lists.
    text = (title.strip() + "\n" + message.strip()).replace("<", "＜").replace(">", "＞")
    if len(text.encode("utf-8")) > 1500:
        raise InvalidEvent("message exceeds the reviewed byte limit")
    return text


def payload_for(provider, text, signing_secret, timestamp):
    if provider == "feishu":
        stamp = str(timestamp)
        key = (stamp + "\n" + signing_secret).encode("utf-8")
        sign = base64.b64encode(hmac.new(key, b"", hashlib.sha256).digest()).decode("ascii")
        return {"timestamp": stamp, "sign": sign, "msg_type": "text", "content": {"text": text}}
    if provider == "wecom":
        return {"msgtype": "text", "text": {"content": text}}
    raise ValueError("unsupported notification provider")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def send_json(url, payload):
    # Real use requires an explicit reviewed group webhook. No redirects or automatic retries.
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            data = response.read(8193)
            if len(data) > 8192:
                return response.status, None
            return response.status, json.loads(data)
    except HTTPError as exc:
        status = exc.code
        exc.close()
        return status, None
    except (URLError, OSError, ValueError):
        return None, None


def classify(provider, status, response):
    if status is None or status >= 500 or status < 200 or 300 <= status < 400:
        return "unknown", None
    if status >= 400:
        return "rejected", status
    field = "code" if provider == "feishu" else "errcode"
    if not isinstance(response, dict) or type(response.get(field)) is not int:
        return "unknown", None
    code = response[field]
    if not -(2**31) <= code < 2**31:
        return "unknown", None
    return ("accepted" if code == 0 else "rejected"), code


class DeliveryLedger:
    """A local lightweight ledger; no message bodies or webhook credentials are retained."""
    def __init__(self, path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS delivery (
                event_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL,
                status TEXT NOT NULL, provider_code INTEGER)""")

    def reserve(self, event_id, content_hash):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            row = db.execute("INSERT OR IGNORE INTO delivery VALUES (?, ?, 'sending', NULL)",
                             (event_id, content_hash))
            if row.rowcount == 1:
                return None
            existing = db.execute("SELECT content_hash, status, provider_code FROM delivery WHERE event_id=?",
                                  (event_id,)).fetchone()
            if existing[0] != content_hash:
                return "conflict", None
            # A crash or concurrent retry cannot establish whether the provider accepted the first call.
            return ("unknown" if existing[1] == "sending" else existing[1]), existing[2]

    def finish(self, event_id, state, code):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("UPDATE delivery SET status=?, provider_code=? WHERE event_id=? AND status='sending'",
                       (state, code, event_id))


class Adapter:
    def __init__(self, provider, endpoint, signing_secret, tenant, ledger, transport=send_json, clock=time.time):
        if not endpoint_ok(provider, endpoint) or not identifier(tenant):
            raise ValueError("invalid reviewed provider endpoint or tenant route")
        if provider == "feishu" and not signing_secret:
            raise ValueError("Feishu signing secret is required")
        self.provider, self.endpoint, self.signing_secret = provider, endpoint, signing_secret
        self.tenant, self.ledger, self.transport, self.clock = tenant, ledger, transport, clock

    def dispatch(self, event):
        text = event_text(event, self.tenant)
        event_id = event["eventId"]
        key = hashlib.sha256((self.provider + "\0" + self.tenant + "\0" + text).encode("utf-8")).hexdigest()
        previous = self.ledger.reserve(event_id, key)
        if previous is not None:
            state, code = previous
            return {"eventId": event_id, "state": state, "providerCode": code, "duplicate": True}

        try:
            status, response = self.transport(self.endpoint, payload_for(
                self.provider, text, self.signing_secret, int(self.clock())))
            state, code = classify(self.provider, status, response)
        except Exception:
            # An interrupted call is ambiguous; do not retry automatically or expose exception contents.
            state, code = "unknown", None
        self.ledger.finish(event_id, state, code)
        return {"eventId": event_id, "state": state, "providerCode": code, "duplicate": False}


def handler_for(adapter, token):
    if not token or len(token) < 24:
        raise ValueError("a non-placeholder internal authentication token is required")

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(10)
            super().setup()

        def log_message(self, *_args):
            pass

        def reply(self, status, value):
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self.reply(200 if self.path == "/healthz" else 404,
                       {"status": "ok"} if self.path == "/healthz" else {"error": "not found"})

        def do_POST(self):
            if self.path != "/v1/events":
                self.reply(404, {"error": "not found"})
                return
            auth = self.headers.get("Authorization", "").encode("utf-8")
            if not hmac.compare_digest(auth, ("Bearer " + token).encode("utf-8")):
                self.reply(401, {"error": "unauthorized"})
                return
            try:
                length = int(self.headers.get("Content-Length", ""))
                if length <= 0 or length > MAX_REQUEST:
                    self.reply(400, {"error": "invalid request size"})
                    return
                event = json.loads(self.rfile.read(length))
                result = adapter.dispatch(event)
                self.reply({"accepted": 200, "rejected": 422, "unknown": 409, "conflict": 409}[result["state"]], result)
            except WrongTenant:
                self.reply(403, {"error": "tenant route mismatch"})
            except (InvalidEvent, ValueError, UnicodeError, TimeoutError):
                self.reply(400, {"error": "invalid event"})
            except sqlite3.Error:
                self.reply(503, {"error": "delivery ledger unavailable; review state before retry"})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    os.umask(0o077)
    env = os.environ
    adapter = Adapter(env.get("TB_NOTIFY_PROVIDER", ""), env.get("TB_NOTIFY_WEBHOOK", ""),
                      env.get("TB_NOTIFY_SIGN_SECRET", ""), env.get("TB_NOTIFY_TENANT_ID", ""),
                      DeliveryLedger(Path(env["TB_NOTIFY_LEDGER"])))
    handler = handler_for(adapter, env.get("TB_NOTIFY_TOKEN", ""))
    with ThreadingHTTPServer((args.host, args.port), handler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
