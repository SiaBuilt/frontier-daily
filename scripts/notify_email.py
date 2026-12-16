#!/usr/bin/env python3
"""Send a one-glance email when a new Frontier brief is published.

Triggered by the GitHub Actions workflow on push to briefs/index.json.
The subject carries the day's headline; the body lists the two weight-3
stories first, then everything else, then a link to the issue.

Env:
  GMAIL_USER          sending Gmail address (default chengxi1209@gmail.com)
  GMAIL_APP_PASSWORD  Gmail app password (required to actually send)
  MAIL_TO             recipient (default chengxi1209@gmail.com)
  PREV_DATE           latest date in the index before this push; skip if same

Local test without sending:
  python3 scripts/notify_email.py --date 2026-12-16 --dry-run
"""
import argparse
import json
import os
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://frontier.siabuilt.com"


def load(day=None):
    index = json.loads((ROOT / "briefs" / "index.json").read_text(encoding="utf-8"))
    if not index:
        raise SystemExit("empty index")
    latest = index[0]
    if day and day != latest["date"]:
        hit = [e for e in index if e["date"] == day]
        if not hit:
            raise SystemExit(f"{day} not in index")
        latest = hit[0]
    brief = json.loads((ROOT / "briefs" / f"{latest['date']}.json").read_text(encoding="utf-8"))
    return latest, brief


def compose(brief):
    date = brief["date"]
    mmdd = date[5:]
    headline = brief["headline"]
    items = [i for s in brief["sections"] for i in s["items"]]
    top = [i for i in items if i.get("weight") == 3]
    rest = [i for i in items if i.get("weight") != 3]

    subject = f"Frontier {mmdd}｜{headline}"

    text = [headline, "", f"{date} · {len(items)} 条 · 主题：{'、'.join(brief.get('themes', []))}", ""]
    if top:
        text.append("▎头条")
        for i, it in enumerate(top, 1):
            text.append(f"{i}. {it['title']}")
            text.append(f"   {it.get('summary', '')}")
            text.append("")
    if rest:
        text.append("▎其余")
        for it in rest:
            who = it.get("who", "")
            text.append(f"· {it['title']}" + (f"（{who}）" if who else ""))
    text.append(f"读全文：{SITE}/#{date}")
    text.append(brief.get("question", ""))
    plain = "\n".join(x for x in text if x is not None).strip()

    def esc(s):
        return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    html = [f"<div style='font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:15px;line-height:1.65;color:#141110;max-width:600px'>",
            f"<div style='font-size:12px;color:#6E6862;letter-spacing:.08em'>FRONTIER · {date}</div>",
            f"<h1 style='font-size:22px;line-height:1.35;margin:6px 0 12px'>{esc(headline)}</h1>",
            f"<div style='font-size:12px;color:#6E6862;margin-bottom:16px'>{len(items)} 条 · {'、'.join(brief.get('themes', []))}</div>"]
    if top:
        html.append("<div style='font-size:12px;color:#E8642C;letter-spacing:.08em;margin:0 0 6px'>头条</div>")
        for it in top:
            html.append(f"<div style='margin:0 0 14px'><div style='font-weight:600;font-size:16px'>{esc(it['title'])}</div>"
                        f"<div style='font-size:13px;color:#3A3531;margin-top:4px'>{esc(it.get('summary',''))}</div></div>")
    if rest:
        html.append("<div style='font-size:12px;color:#6E6862;letter-spacing:.08em;margin:18px 0 6px'>其余</div>")
        for it in rest:
            who = it.get("who", "")
            html.append(f"<div style='margin:0 0 7px;font-size:14px'>· {esc(it['title'])}" +
                        (f"<span style='color:#6E6862;font-size:12px'>（{esc(who)}）</span>" if who else "") + "</div>")
    html.append(f"<div style='margin-top:20px;font-size:13px'><a href='{SITE}/#{date}' style='color:#E8642C'>读全文 → {SITE}/#{date}</a></div>")
    if brief.get("question"):
        html.append(f"<div style='margin-top:16px;font-size:12px;color:#6E6862'>{esc(brief['question'])}</div>")
    html.append("</div>")
    return subject, plain, "\n".join(html)


def send(subject, plain, html, to_addr):
    user = os.environ.get("GMAIL_USER", "chengxi1209@gmail.com")
    pwd = os.environ.get("GMAIL_APP_PASSWORD", "")
    if not pwd:
        print("::warning::GMAIL_APP_PASSWORD 未设置，跳过发送（不影响发布）")
        return 0
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to_addr
    msg.set_content(plain)
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
        s.login(user, pwd)
        s.send_message(msg)
    print(f"sent → {to_addr}: {subject}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--to", default=os.environ.get("MAIL_TO", "chengxi1209@gmail.com"))
    args = ap.parse_args()

    latest, brief = load(args.date)
    prev = os.environ.get("PREV_DATE")
    if prev and prev == latest["date"]:
        print(f"latest date {latest['date']} unchanged (prev {prev}) — skip")
        return 0

    subject, plain, html = compose(brief)
    if args.dry_run:
        print("SUBJECT:", subject)
        print("-" * 60)
        print(plain)
        return 0
    return send(subject, plain, html, args.to)


if __name__ == "__main__":
    sys.exit(main())
