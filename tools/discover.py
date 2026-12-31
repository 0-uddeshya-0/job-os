#!/usr/bin/env python3
"""
discover.py — multi-source job discovery orchestrator.

Runs the selected providers in providers.py, merges + dedupes (by url) + dedupes
against companies you already applied to (registry + board), scores each
lead, and writes ONE unified funnel: data/leads.json.

Search keywords/cities come from config/profile.yml (overridable via flags).

Usage:
  python tools/discover.py                                # default providers
  python tools/discover.py --provider remoteok remotive   # remote only
  python tools/discover.py --was "Working Student AI" --wo Berlin --since 14
  python tools/discover.py --merge extra_leads.json       # fold external leads in
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg
import providers as P

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"; DATA.mkdir(exist_ok=True)
LOGS = ROOT / "logs"; LOGS.mkdir(exist_ok=True)

# Generic noise filters — tune freely.
TITLE_DROP = re.compile(
    r"\b(vertrieb|sales|verkauf|telesales|reinigung|lager|fahrer|pflege|"
    r"security|recruiter|data entry|virtual assistant|clerk|bookkeeper)\b", re.I)
RELEVANT = re.compile(
    r"\b(ki|künstliche intelligenz|\bai\b|ml|machine learning|data|python|"
    r"nlp|llm|genai|analytics|automation|automatis|backend|software|"
    r"developer|engineer)\b", re.I)
STUDENT = re.compile(r"werkstudent|working student|praktik|intern\b|internship", re.I)
SENIOR = re.compile(r"\b(senior|lead|principal|staff|head\b|director|architect|manager)\b", re.I)
ENTRY = re.compile(r"\b(werkstudent|working student|praktik|intern|internship|"
                   r"junior|entry|graduate|trainee|student)\b", re.I)


def known_companies():
    """Companies already on your board/registry — dedupe new leads against them."""
    known = set()
    csv = ROOT / "applications" / "job-board.csv"
    if csv.exists():
        for line in csv.read_text(encoding="utf-8", errors="ignore").splitlines()[1:]:
            parts = line.split(",")
            if len(parts) > 1:
                known.add(parts[1].strip().lower())
    reg = DATA / "registry.json"
    if reg.exists():
        for r in json.loads(reg.read_text(encoding="utf-8")):
            if r.get("company"):
                known.add(r["company"].strip().lower())
    return known


def score(lead):
    s, t = 0, lead["title"]
    if RELEVANT.search(t):
        s += 2
    if STUDENT.search(t):
        s += 1
    if lead["source"] in ("remoteok", "remotive"):
        s += 1  # English-first bonus — useful when local language is your gap
    return s


def main():
    profile = cfg.load()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", nargs="+", default=P.DEFAULT_PROVIDERS,
                    choices=list(P.PROVIDERS))
    ap.add_argument("--was", action="append", help="keyword(s); repeatable")
    ap.add_argument("--wo", action="append", help="city/ies; repeatable")
    ap.add_argument("--umkreis", type=int,
                    default=cfg.get(profile, "search.radius_km", 40))
    ap.add_argument("--size", type=int, default=25)
    ap.add_argument("--since", type=int, default=30,
                    help="only postings from the last N days")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--merge", help="JSON array of external leads to fold in")
    a = ap.parse_args()

    kws = a.was or cfg.get(profile, "search.keywords", [])
    cities = a.wo or cfg.get(profile, "search.cities", [])
    remote_q = cfg.get(profile, "search.remote_keywords", ["data", "python"])
    if not kws or not cities:
        sys.exit("No search keywords/cities — set them in config/profile.yml "
                 "under `search:` or pass --was / --wo.")

    raw, per = [], {}
    for name in a.provider:
        got = P.PROVIDERS[name](keywords=kws, cities=cities, radius_km=a.umkreis,
                                size=a.size, since_days=a.since,
                                remote_keywords=remote_q)
        per[name] = len(got)
        raw += got
        print(f"  · {name:14} {len(got):4} leads", file=sys.stderr)

    if a.merge and Path(a.merge).exists():
        for j in json.loads(Path(a.merge).read_text(encoding="utf-8")):
            raw.append(P._norm(j.get("source", "external"),
                               j.get("title") or j.get("role"), j.get("company"),
                               j.get("location"), j.get("url"), j.get("posted", "")))

    seen, leads = set(), []
    for L in raw:
        key = L["url"] or (L["company"].lower() + "|" + L["title"].lower())
        if key and key not in seen:
            seen.add(key)
            leads.append(L)

    known = known_companies()
    for L in leads:
        L["new"] = L["company"].lower() not in known
        drop = bool(TITLE_DROP.search(L["title"]))
        if L["source"] in ("remoteok", "remotive"):
            if SENIOR.search(L["title"]) or not ENTRY.search(L["title"]):
                drop = True  # global feeds skew senior — keep entry-level only
        L["drop"] = drop
        L["score"] = score(L)

    leads.sort(key=lambda L: (L["new"], L["score"], L["posted"]), reverse=True)
    (DATA / "leads.json").write_text(
        json.dumps(leads, ensure_ascii=False, indent=2), encoding="utf-8")
    with (LOGS / "discover.log").open("a", encoding="utf-8") as fh:
        fh.write(f"{dt.datetime.now().isoformat(timespec='seconds')}  "
                 f"providers={'+'.join(a.provider)}  {per}  "
                 f"-> {len(leads)} unique, {sum(L['new'] for L in leads)} new\n")

    fresh = [L for L in leads if L["new"] and not L["drop"] and L["score"] >= 3]
    print(f"\n=== DISCOVERY — {len(leads)} unique, {sum(L['new'] for L in leads)} new "
          f"({', '.join(f'{k}:{v}' for k, v in per.items())}) ===")
    print(f"Top {min(a.top, len(fresh))} NEW relevant leads:\n")
    for L in fresh[:a.top]:
        print(f"[{L['score']}] {L['source'][:6]:6} {L['company'][:30]:30} "
              f"{L['title'][:44]:44} {L['location'][:18]:18} {L['url']}")
    print(f"\nUnified funnel -> data/leads.json ({len(leads)} leads). "
          f"Next: python tools/apply.py list")


if __name__ == "__main__":
    main()
