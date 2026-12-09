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
    tz = dt.timezone(dt.timedelta(hours=8))
    now = dt.datetime.now(tz)
    # GitHub 的 cron 经常延迟，可能拖到次日凌晨才跑。当地 09:00 前当天那期还没到期，
    # 此时应比对昨天，否则会把「还没到出刊时间」误判成漏刊。
    expected_date = now.date() if now.hour >= 9 else now.date() - dt.timedelta(days=1)
    date = os.environ.get("CHECK_DATE") or expected_date.isoformat()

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

    latest = index[0].get("date") or "" 
    print(f"now {now:%Y-%m-%d %H:%M} +08:00 | expected >= {date} | latest {latest} ({index[0].get('headline', '')})")
    if latest < date:
        print(f"::error::早报未更新：期望不早于 {date}，最新一期是 {latest}")
        return 1
    print("ok: brief is up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
