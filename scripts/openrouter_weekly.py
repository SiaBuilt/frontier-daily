#!/usr/bin/env python3
"""Fetch OpenRouter's weekly Top-10 token leaderboard and append a point to pulse.json.

Runs without an LLM: fetch the public rankings page, parse the first table,
sum the top-10 token counts, and append one point keyed by the data cutoff date.

Idempotent: if the point for that cutoff already exists, nothing changes.

Usage:
    python3 scripts/openrouter_weekly.py            # append (writes pulse.json)
    python3 scripts/openrouter_weekly.py --dry-run  # print what would change
"""
import argparse
import datetime as dt
import json
import re
import sys
import urllib.request
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://openrouter.ai/rankings?view=week"
UA = "frontier-daily-bot/1.0 (+https://frontier.siabuilt.com)"


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html", "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", "replace")


def parse_cutoff(html: str) -> dt.date:
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", " ", html, flags=re.S))).split())
    m = re.search(r"Usage data through ([A-Z][a-z]{2} \d{1,2}, \d{4})", text)
    if not m:
        raise SystemExit("could not find 'Usage data through <date>' on the page")
    return dt.datetime.strptime(m.group(1), "%b %d, %Y").date()


def parse_top10(html: str):
    tables = re.findall(r"<table.*?</table>", html, re.S)
    if not tables:
        raise SystemExit("no <table> found on the rankings page")
    rows = re.findall(r"<tr.*?</tr>", tables[0], re.S)
    comps = []
    for row in rows[1:]:
        cells = [
            unescape(re.sub(r"<[^>]+>", "", c)).strip()
            for c in re.findall(r"<t[hd].*?</t[hd]>", row, re.S)
        ]
        if len(cells) < 4:
            continue
        raw = cells[3].replace("T tokens", "").replace("T", "").strip()
        try:
            value = float(raw)
        except ValueError:
            continue
        comps.append({"model": cells[1].rstrip(" *"), "value": value, "unit": "T tokens"})
    if len(comps) != 10:
        raise SystemExit(f"expected 10 rows in the leaderboard, parsed {len(comps)}")
    return comps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    html = fetch(URL)
    cutoff = parse_cutoff(html)
    comps = parse_top10(html)
    total = round(sum(c["value"] for c in comps), 2)
    start = cutoff - dt.timedelta(days=6)

    pulse_path = ROOT / "pulse.json"
    pulse = json.loads(pulse_path.read_text(encoding="utf-8"))
    metric = next(m for m in pulse["metrics"] if m["id"] == "openrouter")

    if any(p.get("periodEnd") == cutoff.isoformat() for p in metric["points"]):
        print(f"already recorded for {cutoff} — nothing to do")
        return 0

    today = dt.date.today().isoformat()
    point = {
        "date": start.isoformat(),
        "value": total,
        "periodStart": start.isoformat(),
        "periodEnd": cutoff.isoformat(),
        "timezone": "UTC",
        "addedAt": today,
        "src": "OpenRouter Rankings · This Week",
        "url": URL,
        "retrievedAt": today,
        "license": "CC BY 4.0",
        "components": comps,
        "calculation": " + ".join(str(c["value"]) for c in comps) + f" = {total} T tokens",
        "note": (
            f"截至 {cutoff.isoformat()} 的滚动 7 日；date 记窗口起始日。"
            "官方 Top 10 显示值求和，因原值已四舍五入为近似值，不是全平台总量；上游可能修订该窗口。"
        ),
        "comparability": "加速度为三个披露点的二阶差分，非实时值。",
    }

    print(f"{start} → {cutoff}: {total} T tokens (top: {comps[0]['model']} {comps[0]['value']}T)")
    if args.dry_run:
        print(json.dumps(point, ensure_ascii=False, indent=1)[:400] + " ...")
        return 0

    metric["points"].append(point)
    pulse["updatedAt"] = today
    pulse_path.write_text(
        json.dumps(pulse, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print("pulse.json updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
