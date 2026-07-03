#!/usr/bin/env python3
"""
status.py — canonical application-status updates.

Pipeline (status normalization adapted from santifer/career-ops, MIT):
  prepped -> ready_apply / draft_ready -> applied -> in_review
          -> interview -> offer     (terminal: rejected / withdrawn / ghosted)

Usage:
  python tools/status.py set <folder> applied [--date 2026-09-01] [--note "via email"]
  python tools/status.py show [--only applied]

Setting `applied` stamps applied_date (today if omitted), schedules a
follow-up (+7 days), rebuilds the dashboard, and logs the change.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "applications"
LOGS = ROOT / "logs"; LOGS.mkdir(exist_ok=True)
PIPELINE = ["prepped", "ready_apply", "draft_ready", "applied", "in_review",
            "interview", "offer", "rejected", "withdrawn", "ghosted"]
FOLLOWUP_DAYS = 7


def manifest(folder):
    p = (APPS / folder) if not str(folder).startswith("/") else Path(folder)
    p = p / "manifest.json" if p.is_dir() else p
    if not p.exists():
        sys.exit(f"no manifest at {p} — run tools/build_dashboard.py first "
                 f"or check the folder name")
    return p, json.loads(p.read_text(encoding="utf-8"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("folder"); s.add_argument("status")
    s.add_argument("--date", default=""); s.add_argument("--note", default="")
    sh = sub.add_parser("show"); sh.add_argument("--only", default="")
    a = ap.parse_args()

    if a.cmd == "set":
        if a.status not in PIPELINE:
            sys.exit(f"status must be one of: {', '.join(PIPELINE)}")
        p, man = manifest(a.folder)
        man["status"] = a.status
        today = dt.date.today().isoformat()
        if a.status == "applied":
            man["applied_date"] = a.date or today
            due = dt.date.fromisoformat(man["applied_date"]) + dt.timedelta(days=FOLLOWUP_DAYS)
            man["follow_up_due"] = due.isoformat()
        if a.note:
            man["notes"] = (man.get("notes", "") + f"\n[{today}] {a.note}").strip()
        p.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
        with LOGS.joinpath("status.log").open("a", encoding="utf-8") as fh:
            fh.write(f"{dt.datetime.now().isoformat(timespec='seconds')}  "
                     f"{man['id']} -> {a.status}{('  ' + a.note) if a.note else ''}\n")
        import build_dashboard
        build_dashboard.build()
        print(f"{man['id']} -> {a.status}"
              + (f"  (applied {man['applied_date']}, follow up "
                 f"{man.get('follow_up_due')})" if a.status == "applied" else "")
              + "  · dashboard refreshed")

    elif a.cmd == "show":
        rows = [json.loads(m.read_text(encoding="utf-8"))
                for m in APPS.glob("*/manifest.json")]
        order = {s: i for i, s in enumerate(PIPELINE)}
        rows.sort(key=lambda r: order.get(r.get("status", "prepped"), 99))
        for r in rows:
            if a.only and r.get("status") != a.only:
                continue
            print(f"{r.get('status', '?'):12} {r.get('company', '')[:30]:30} "
                  f"{r.get('applied_date', ''):11} {r['id']}")


if __name__ == "__main__":
    main()
