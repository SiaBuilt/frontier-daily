#!/usr/bin/env python3
"""Alert only when the Frontier brief is genuinely stale or broken.

This runs as a daily GitHub Actions health check. Because a failed run sends an
email, the bar for failing is deliberately high — a single late generation, a
late-firing cron, or a transient network error must NOT page anyone.

Decision table (all times Asia/Shanghai):

    age = today - newest issue date, in days

    age 0                       -> ok        (今天已出刊)
    age 1 and now >= 12:00      -> fail      (今天该出了还没出)
    age >= 2                    -> fail      (连续两天没有)
    anything else               -> ok        (含凌晨跑、跨零点等延迟场景)
    newest issue JSON 坏 / 字段缺 -> fail      (内容坏了，与时间无关)
    index 抓不到（重试 3 次后）  -> 只警告，不失败 (网络问题不归你管)

The integrity check runs regardless of how fresh the issue is: a published-but-
broken issue is worse than a missing one, because the page loads and looks fine.

Usage:
    python3 scripts/check_brief_published.py
    CHECK_DATE=2026-01-01 python3 scripts/check_brief_published.py   # simulate a day
    CHECK_NOW=2026-12-10T03:50:00 python3 scripts/check_brief_published.py  # simulate时间点
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request

BASE = "https://frontier.siabuilt.com/briefs/"
INDEX = BASE + "index.json"
HEADERS = {"User-Agent": "frontier-healthcheck/1.0", "Accept-Encoding": "identity"}
RETRIES = 3
RETRY_DELAY = 15


def fetch_json(url: str):
    last = None
    for attempt in range(1, RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            print(f"fetch attempt {attempt}/{RETRIES} failed: {exc}")
            if attempt < RETRIES:
                time.sleep(RETRY_DELAY)
    raise last  # type: ignore[misc]


def now_cst() -> dt.datetime:
    only_day = os.environ.get("CHECK_DATE")
    if only_day:
        d = dt.date.fromisoformat(only_day)
        return dt.datetime(d.year, d.month, d.day, 12, 0, tzinfo=dt.timezone(dt.timedelta(hours=8)))
    raw = os.environ.get("CHECK_NOW")
    if raw:
        parsed = dt.datetime.fromisoformat(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone(dt.timedelta(hours=8)))
        return parsed
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))


def main() -> int:
    now = now_cst()

    try:
        index = fetch_json(INDEX)
    except Exception as exc:  # noqa: BLE001
        # 网络/站点问题不该给用户发邮件：这类故障自愈率高，且无法据此行动。
        print(f"::warning::index 读取失败（已重试 {RETRIES} 次），本次不告警：{exc}")
        return 0

    if not index:
        print("::error::briefs/index.json 是空的")
        return 1

    latest = index[0].get("date") or ""
    try:
        age = (now.date() - dt.date.fromisoformat(latest)).days
    except ValueError:
        print(f"::error::索引里的日期无法解析：{latest!r}")
        return 1

    print(f"now {now:%Y-%m-%d %H:%M} +08:00 | latest {latest} (age {age}d) | {index[0].get('headline', '')}")

    stale = age >= 2 or (age == 1 and now.hour >= 12)
    if stale:
        print(f"::error::早报已 {age} 天未更新，最新一期是 {latest}")
        return 1
    print("ok: 日期在容忍范围内")

    # ---- 内容完整性：与时间无关，坏了就报 ----
    try:
        brief = fetch_json(BASE + latest + ".json")
    except Exception as exc:  # noqa: BLE001
        print(f"::error::最新一期 {latest}.json 取不到：{exc}")
        return 1

    if brief.get("date") != latest:
        print(f"::error::{latest}.json 内的 date 是 {brief.get('date')}，与索引不一致")
        return 1

    items = [i for s in (brief.get("sections") or []) for i in (s.get("items") or [])]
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
