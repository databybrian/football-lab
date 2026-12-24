#!/usr/bin/env python3
"""Football Lab - post the matchweek digest to a Telegram channel.

Run from the repo root after matchweek_digest.py:
    python analysis/send_telegram.py

Reads <out-dir>/digest.json and words a shorter, phone-friendly version of the email digest from the same figures.
Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in the environment; if either is missing it does nothing.
Posts nothing on a baseline run or when there are no new matches (so a re-run does not post twice), unless --test.
It always exits 0: a failed send is a warning, never a failed build. The token is never printed. Standard library only.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matchweek_digest import intro_line, long_date, ordinal, pct, pts_w  # noqa: E402

LIMIT = 4096  # Telegram's limit for one message


SITE = "https://databybrian.github.io/football-lab/"
ICON = {"title": "\U0001F3C6", "top4": "\U0001F51D", "rel": "\u26A0\uFE0F"}  # which race the figures are about
RACE = {"rel": "were relegated", "top4": "finished in the top four", "title": "won the title"}


TOP = 3  # clubs shown on Telegram; the email carries the rest


def story_block(s):
    """One club in three lines plus its name."""
    r, h, lens = s["season"], s["history"], s["lens"]
    event = s["events"][0]
    if s["kinds"][0] == "line" and " to " in event:  # say where they are now, not where they came from
        event = "now " + event.split(" to ", 1)[1]
    out = [event[0].upper() + event[1:] + "."]
    if r["games_left"] > 0 and s["kinds"][0] != "pace":
        floor = "no-return line" if lens == "rel" else "floor line"
        out.append(f"Season pace: about {r['total_at_last_game']} pts ({floor} {r['floor']}, 60% line {r['line60']})")
    if h["n"]:
        lo, hi = h["ci"]
        small = ", small sample" if h["n"] < 30 else ""
        out.append(f"History: {h['k']} of {h['n']} similar teams {RACE[lens]} "
                   f"({pct(h['k'] / h['n'])}; 95% interval {pct(lo)}\u2013{pct(hi)}{small})")
    return f"{ICON[lens]} {s['team']} \u00b7 {ordinal(s['rank'])}, {pts_w(s['pts'])}", "\n".join(out)


def blocks(p):
    """The digest as a list of blocks, each (heading or "", body). Much shorter than the email."""
    out = [(f"\u26BD Football Lab \u00b7 {p['season']}",
            f"{long_date(p['run_date'])} \u00b7 {p['matches_delta']} new matches")]
    if not p["stories"]:
        out.append(("", intro_line(p)))
    out += [story_block(s) for s in p["stories"][:TOP]]
    out.append(("\U0001F4CA Where things stand", "\n".join(f"\u2022 {x}" for x in p["stand"])))
    foot = f"Results since {p['first_season']}. Describes past cases, not a prediction.\n\n" + link(SITE, "Check any club on Football Lab")
    if p.get("support_url"):
        foot += "\n" + link(p["support_url"], "Buy me a coffee")
    out.append(("", foot))
    return out


def link(url, text):
    """A marker that messages() turns into an HTML link after escaping."""
    return f"\x01{url}\x02{text}\x03"


def to_html(text):
    return re.sub("\x01(.*?)\x02(.*?)\x03", r'<a href="\1">\2</a>', html.escape(text, quote=False))


def messages(p, limit=LIMIT):
    """Join blocks into as few messages as fit; a block is only cut if it is longer than a whole message."""
    msgs, cur, size = [], [], 0
    for head, body in blocks(p):
        plain = (head + "\n" if head else "") + body
        rich = (f"<b>{html.escape(head, quote=False)}</b>\n" if head else "") + to_html(body)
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
