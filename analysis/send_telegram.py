#!/usr/bin/env python3
"""Football Lab - post the matchweek digest to a Telegram channel.

Run from the repo root after matchweek_digest.py:
    python analysis/send_telegram.py

Reads <out-dir>/digest.json and words it exactly as the email digest does (it reuses the same functions).
Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the environment; if either is missing it does nothing.
Posts nothing on a baseline run or when there are no new matches (so a re-run does not post twice), unless --test.
It always exits 0: a failed send is a warning, never a failed build. The token is never printed. Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matchweek_digest import intro_line, long_date, story_lines  # noqa: E402

LIMIT = 4096  # Telegram's limit for one message


def blocks(p):
    """The digest as a list of blocks, each (heading or "", body). Same order and words as digest.md."""
    out = [(f"Football Lab: weekly digest ({p['season']})",
            f"Run: {p['run_date']} · Matches played: {p['matches_played']} ({p['matches_delta']:+d} since last digest) · Source: {p['source']}"),
           ("", intro_line(p))]
    if p.get("opener"):
        out.append(("This week in one line", p["opener"]))
    for i, s in enumerate(p["stories"], 1):
        head, body = story_lines(s, p["min_share"])
        out.append((f"{i}. {head}", "\n\n".join(body)))
    if p.get("fixtures_built"):
        out.append(("", f"Fixture dates as scheduled on {long_date(p['fixtures_built'])}."))
    out.append(("Where things stand", "\n".join(f"• {x}" for x in p["stand"])))
    foot = f"Plain counting on real Premier League results ({p['first_season']} onward). Describes past cases, not a prediction."
    if p.get("support_url"):
        foot += f"\n\nFootball Lab is free, with no ads. If it helps, you can buy me a coffee: {p['support_url']}"
    out.append(("", foot))
    return out


def messages(p, limit=LIMIT):
    """Join blocks into as few messages as fit; a block is only cut if it is longer than a whole message."""
    msgs, cur, size = [], [], 0
    for head, body in blocks(p):
        plain = (head + "\n" if head else "") + body
        rich = (f"<b>{html.escape(head, quote=False)}</b>\n" if head else "") + html.escape(body, quote=False)
        parts = [(rich, len(plain))]
        if len(plain) > limit:  # very unlikely: cut on line breaks, without bold
            parts, chunk = [], ""
            for line in plain.split("\n"):
                line = line[:limit]
                if chunk and len(chunk) + 1 + len(line) > limit:
                    parts.append((html.escape(chunk, quote=False), len(chunk)))
                    chunk = line
                else:
                    chunk = f"{chunk}\n{line}" if chunk else line
            parts.append((html.escape(chunk, quote=False), len(chunk)))
        for text, n in parts:
            if cur and size + 2 + n > limit:
                msgs.append("\n\n".join(cur))
                cur, size = [], 0
            size += n + (2 if cur else 0)
            cur.append(text)
    if cur:
        msgs.append("\n\n".join(cur))
    return msgs


def send(token, chat, text):
    """Returns "" on success, else a short reason. Never includes the URL, which holds the token."""
    data = json.dumps({"chat_id": chat, "text": text, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return "" if json.load(r).get("ok") else "Telegram did not confirm the message"
    except urllib.error.HTTPError as e:
        try:
            why = json.load(e).get("description", "")
        except Exception:
            why = ""
        return f"HTTP {e.code} {why}".strip()
    except Exception as e:
        return type(e).__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="outputs")
    ap.add_argument("--test", action="store_true", help="send even with no new matches, marked as a test")
    args = ap.parse_args()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        print("telegram: secrets not set, skipped")
        return
    try:
        p = json.loads((Path(args.out_dir) / "digest.json").read_text(encoding="utf-8"))
        if not args.test and (p["baseline"] or p["matches_delta"] <= 0):
            print("telegram: baseline or no new matches, nothing posted")
            return
        msgs = messages(p, LIMIT - 20)  # room for the test label
        if args.test:
            msgs[0] = "Test message\n\n" + msgs[0]
        for i, m in enumerate(msgs, 1):
            why = send(token, chat, m)
            if why:
                print(f"::warning::Telegram send failed at message {i} of {len(msgs)}: {why}")
                return
        print(f"telegram: sent {len(msgs)} message(s)")
    except Exception as e:
        print(f"::warning::Telegram step failed: {type(e).__name__}")


if __name__ == "__main__":
    main()
