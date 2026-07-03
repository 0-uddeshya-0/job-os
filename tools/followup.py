#!/usr/bin/env python3
"""
followup.py — follow-up cadence (adapted from santifer/career-ops, MIT).

Reads every manifest and tells you who to nudge today:
  applied + 7d,  no reply  -> 1st follow-up due
  applied + 14d, no reply  -> final nudge, then consider it ghosted
  interview                -> thank-you (1d) + check-in (~5d)

It only surfaces reminders — it never sends anything.
Writes data/follow-ups.md and prints the short list.

Usage:  python tools/followup.py [--days 7]
"""
import argparse
import datetime as dt
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "applications"
DATA = ROOT / "data"; DATA.mkdir(exist_ok=True)
LOGS = ROOT / "logs"; LOGS.mkdir(exist_ok=True)


def days_since(d):
    try:
        return (dt.date.today() - dt.date.fromisoformat(d)).days
    except (ValueError, TypeError):
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=7)
    a = ap.parse_args()
    rows = [json.loads(m.read_text(encoding="utf-8"))
            for m in APPS.glob("*/manifest.json")]
    due, overdue, interview, waiting = [], [], [], []
    for r in rows:
        st = r.get("status")
        if st == "applied":
            n = days_since(r.get("applied_date", ""))
            if n is None:
                continue
            tag = (r["company"], r.get("contact_email", ""), n, r["id"])
            (overdue if n >= 14 else due if n >= a.days else waiting).append(tag)
        elif st == "interview":
            interview.append((r["company"], r.get("contact_email", ""),
                              days_since(r.get("applied_date", "")) or "?", r["id"]))

    lines = [f"# Follow-ups — {dt.date.today().isoformat()}", ""]

    def block(title, items, hint):
        lines.append(f"## {title} ({len(items)})")
        if not items:
            lines.append("_none_")
        for c, e, n, i in sorted(items, key=lambda x: -(x[2] if isinstance(x[2], int) else 0)):
            lines.append(f"- **{c}** — {n}d since applied — "
                         f"{e or 'no email (portal)'} — `{i}` — {hint}")
        lines.append("")

    block("Interview — thank-you / check-in", interview, "send thank-you / polite check-in")
    block("Overdue (≥14d) — final nudge", overdue, "one short final follow-up")
    block(f"Due (≥{a.days}d) — 1st follow-up", due, "polite one-line nudge")
    block("Waiting (<7d) — no action yet", waiting, "hold")
    (DATA / "follow-ups.md").write_text("\n".join(lines), encoding="utf-8")
    with LOGS.joinpath("followup.log").open("a", encoding="utf-8") as fh:
        fh.write(f"{dt.datetime.now().isoformat(timespec='seconds')}  "
                 f"due={len(due)} overdue={len(overdue)} "
                 f"interview={len(interview)} waiting={len(waiting)}\n")
    print("Follow-ups -> data/follow-ups.md")
    print(f"  interview check-ins: {len(interview)} · overdue: {len(overdue)} · "
          f"due now: {len(due)} · still waiting: {len(waiting)}")
    for c, e, n, i in sorted(due + overdue, key=lambda x: -x[2])[:12]:
        print(f"   {n:3}d  {c[:34]:34} {e or '(portal — no email)'}")


if __name__ == "__main__":
    main()
