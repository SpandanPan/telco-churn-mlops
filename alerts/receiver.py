"""A tiny webhook receiver standing in for on-call (Slack, PagerDuty, email in production).

Grafana's contact point POSTs a JSON notification here; we print one line per alert:
    NOTIFICATION FIRING: <summary> | rule: Monthly charges drift
Read it with:  make grafana-alerts   (docker compose logs alerts)
"""

import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        try:
            msg = json.loads(body or b"{}")
        except json.JSONDecodeError:
            print(f"[{now}] received a non-JSON body ({len(body)} bytes)", flush=True)
            msg = {}
        status = str(msg.get("status", "unknown")).upper()
        alerts = msg.get("alerts") or [{}]
        for a in alerts:
            labels = a.get("labels", {})
            name = (
                labels.get("alertname")
                or msg.get("commonLabels", {}).get("alertname")
                or msg.get("title", "?")
            )
            summary = (a.get("annotations", {}) or {}).get("summary", "")
            values = a.get("valueString", "")
            print(
                f"[{now}] NOTIFICATION {str(a.get('status', status)).upper()}: "
                f"{summary or values or '(no summary)'} | rule: {name}",
                flush=True,
            )
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok\n")

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"alerts receiver is up; Grafana POSTs notifications here\n")

    def log_message(self, *args):  # keep the log to notifications only
        pass


if __name__ == "__main__":
    print("alerts receiver listening on :9000", flush=True)
    HTTPServer(("0.0.0.0", 9000), Receiver).serve_forever()
