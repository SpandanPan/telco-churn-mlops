"""Send live traffic to the API: real-time scoring, one HTTP request per customer.

    python scripts/send_traffic.py              # 20 customers from each of the 14 days
    python scripts/send_traffic.py --per-day 5 --url http://localhost:8001

Each customer is taken from data/incoming/<day>.csv and POSTed to /predict with its
event_date, so the API's rows line up with the batch rows in Grafana (source = 'api').
Only the standard library is used, so it runs anywhere.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from config import FEATURES, INCOMING_DIR  # noqa: E402


def post(url: str, payload: dict) -> dict:
    req = urllib.request.Request(
        f"{url}/predict",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8001")
    ap.add_argument("--per-day", type=int, default=20)
    args = ap.parse_args()

    sent = churners = 0
    for path in sorted(INCOMING_DIR.glob("*.csv")):
        day = path.stem
        df = pd.read_csv(path).sample(args.per_day, random_state=7)
        for rec in df[["customer_id", *FEATURES]].to_dict("records"):
            payload = {k: (v.item() if hasattr(v, "item") else v) for k, v in rec.items()}
            payload["event_date"] = day
            try:
                out = post(args.url, payload)
            except urllib.error.URLError as e:
                raise SystemExit(f"API not reachable at {args.url}: {e}. Is `docker compose up` running?")
            sent += 1
            churners += out["will_churn"]
        print(f"{day}: sent {len(df)}", flush=True)
    print(f"done: {sent} requests, {churners} predicted churners, model {out['model_version']}")


if __name__ == "__main__":
    main()
