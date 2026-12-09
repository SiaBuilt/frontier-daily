#!/usr/bin/env python3
"""Fail if the Frontier brief is stale or the newest issue is broken.

Used by the daily GitHub Actions health check so a missed generation surfaces
as a failed run (which notifies the repository owner) instead of silently
going stale. Two things are checked:

1. freshness — the newest issue is not older than expected, allowing for
   GitHub's cron firing hours late (before 09:00 +08:00 the current day's
   issue is not due yet, so yesterday is the expectation);
2. integrity — the newest issue JSON is fetchable, its date matches the
   index, and its item count matches the count recorded in the index.

Usage:
    python3 scripts/check_brief_published.py
    CHECK_DATE=2026-01-01 python3 scripts/check_brief_published.py   # test the failure path
"""
import datetime as dt
import json
import os
import sys
import urllib.request

BASE = "https://frontier.siabuilt.com/briefs/"
INDEX = BASE + "index.json"
HEADERS = {"User-Agent": "frontier-healthcheck/1.0", "Accept-Encoding": "identity"}


def fetch_json(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    tz = dt.timezone(dt.timedelta(hours=8))
    now = dt.datetime.now(tz)
    # GitHub 的 cron 经常延迟，可能拖到次日凌晨才跑。当地 09:00 前当天那期还没到期，
    # 此时应比对昨天，否则会把「还没到出刊时间」误判成漏刊。
    expected_date = now.date() if now.hour >= 9 else now.date() - dt.timedelta(days=1)
    date = os.environ.get("CHECK_DATE") or expected_date.isoformat()

    try:
        index = fetch_json(INDEX)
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
    print("ok: 日期新鲜")

    # 内容完整性：活着但其实推坏了的 JSON，比没推更糟
    try:
        brief = fetch_json(BASE + latest + ".json")
    except Exception as exc:  # noqa: BLE001
        print(f"::error::最新一期 {latest}.json 取不到：{exc}")
        return 1

    if brief.get("date") != latest:
        print(f"::error::{latest}.json 内的 date 是 {brief.get('date')}，与索引不一致")
        return 1

    sections = brief.get("sections") or []
    items = [i for s in sections for i in (s.get("items") or [])]
    if not items:
        print(f"::error::{latest}.json 没有任何条目")
        return 1

    expected_count = index[0].get("count")
    if expected_count is not None and expected_count != len(items):
        print(f"::error::索引记 {expected_count} 条，{latest}.json 实际 {len(items)} 条")
        return 1

    for item in items:
        for field in ("id", "title", "url", "summary"):
            if not str(item.get(field) or "").strip():
                print(f"::error::{latest}.json 条目 {item.get('id')} 缺 {field}")
                return 1

    print(f"ok: {latest} 共 {len(items)} 条，字段完整")
    return 0


if __name__ == "__main__":
    sys.exit(main())
