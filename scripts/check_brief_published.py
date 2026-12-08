#!/usr/bin/env python3
"""Fail if today's Frontier brief is not live yet.

Used by the daily health check so a missed 08:00 run surfaces as a failed
GitHub Actions run (which notifies the repository owner) instead of silently
going stale.

    python3 scripts/check_brief_published.py
    CHECK_DATE=2026-01-01 python3 scripts/check_brief_published.py   # test the failure path
"""
import datetime as dt
import json
import os
import sys
import urllib.request

INDEX = "https://frontier.siabuilt.com/briefs/index.json"


def main() -> int:
    date = os.environ.get("CHECK_DATE") or dt.datetime.now(
        dt.timezone(dt.timedelta(hours=8))
    ).strftime("%Y-%m-%d")

    req = urllib.request.Request(
        INDEX, headers={"User-Agent": "frontier-healthcheck/1.0", "Accept-Encoding": "identity"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            index = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - surface any fetch problem as a failure
        print(f"::error::could not read {INDEX}: {exc}")
        return 1

    if not index:
        print("::error::briefs/index.json is empty")
        return 1

    latest = index[0].get("date")
    print(f"expected {date}, latest published {latest} ({index[0].get('headline', '')})")
    if latest != date:
        print(f"::error::今日（{date}）早报未上线，最新一期是 {latest}")
        return 1
    print("ok: today's brief is live")
    return 0


if __name__ == "__main__":
    sys.exit(main())
