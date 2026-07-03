#!/usr/bin/env python3
"""
apply.py — one-shot application scaffolding.

Turns "prep this job" into a few commands. The mechanical parts are fully
automated; the two creative files (the CV profile line + the cover-letter
body) are yours (or your agent's) — apply.py scaffolds them with clearly
marked placeholders so nothing half-written ever gets sent by accident.

Subcommands:
  list                              show data/leads.json with indices
  from-lead <i> [--folder slug]     scaffold a folder from leads.json[i]
  new --company C --role R --url U [--location L --contact EMAIL --lang FLAG]
  tailor <folder> "<objective>"     tailored cv.tex (master CV + profile line)
  build <folder>                    compile cv -> render letter ->
                                    application.pdf -> manifest -> dashboard

Typical flow:
  python tools/apply.py from-lead 3
  # write applications/<folder>/cover-letter.md (see the scaffold's markers)
  python tools/apply.py tailor applications/<folder> "One truthful profile line…"
  python tools/apply.py build  applications/<folder>
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "applications"
MASTER_TEX = ROOT / "cv" / "master-cv.tex"
MASTER_PDF = ROOT / "cv" / "master-cv.pdf"
MARKER = "% ====================== EDUCATION ======================"


def slug(company, role):
    s = re.sub(r"[^a-z0-9]+", "_", f"{company} {role}".lower()).strip("_")
    return re.sub(r"_+", "_", s)[:48]


def scaffold(profile, company, role, url, location="", contact="", lang="", source=""):
    folder = APPS / slug(company, role)
    folder.mkdir(parents=True, exist_ok=True)
    m = re.search(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}", contact or "")
    email = m.group(0) if m else ""
    (folder / "job.txt").write_text(
        f"{role} — {company}" + (f" · {location}" if location else "") + "\n"
        f"Apply: {url}\nSource: {source or 'manual'}\n"
        f"Language: {lang or '(check the JD — required language level?)'}\n"
        f"Contact: {contact or '(none listed)'}\n\n"
        f"Fit: (fill after reading the JD; run tools/tailor.py for the "
        f"keyword/dealbreaker check)\n", encoding="utf-8")
    if MASTER_PDF.exists() and not (folder / "cv.pdf").exists():
        shutil.copy(MASTER_PDF, folder / "cv.pdf")  # master CV until tailored
    if not (folder / "cover-letter.md").exists():
        honesty = profile.get("honesty_note", "")
        start = cfg.get(profile, "availability.earliest_start", "")
        (folder / "cover-letter.md").write_text(
            f"**Cover Letter — {role}**\n**{company}**\n\n"
            "Dear Hiring Team,   <!-- REPLACE with the named contact if the JD lists one -->\n\n"
            "<< 1 hook line: what THEY build × why YOU, concretely >>\n\n"
            "<< 2 bullets mapping YOUR real projects to the JD's actual asks. "
            "Cite outcomes, not adjectives. Never claim a skill not in your "
            "profile.yml — flag gaps honestly instead. >>\n\n"
            + (f"{honesty}\n\n" if honesty else "")
            + (f"I can start from {start}, flexible around my studies.\n\n" if start else "")
            + "Best regards,\n" + profile.get("signature", profile["name"]).strip()
            + "\n", encoding="utf-8")
    man = {"id": folder.name, "company": company, "role": role,
           "location": location, "source": source or "manual", "url": url,
           "contact": contact, "contact_email": email,
           "language_flag": lang or "?", "fit": "", "status": "prepped",
           "draft_id": "", "applied_date": "", "notes": ""}
    (folder / "manifest.json").write_text(
        json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder


def tailor(folder: Path, objective: str) -> bool:
    if not MASTER_TEX.exists():
        sys.exit("No cv/master-cv.tex — copy cv/master-cv.example.tex and make it yours.")
    tex = MASTER_TEX.read_text(encoding="utf-8")
    if MARKER not in tex:
        sys.exit(f"cv/master-cv.tex must contain the marker line:\n{MARKER}")
    prof = ("% ====================== PROFILE ======================\n"
            "\\vspace{5pt}{\\small " + objective + "}\\par\n\n")
    (folder / "cv.tex").write_text(tex.replace(MARKER, prof + MARKER, 1),
                                   encoding="utf-8")
    r = subprocess.run(["tectonic", "cv.tex"], cwd=folder,
                       capture_output=True, text=True)
    return r.returncode == 0


def build(folder: Path, profile: dict):
    if (folder / "cv.tex").exists():
        subprocess.run(["tectonic", "cv.tex"], cwd=folder,
                       capture_output=True, text=True)
    md = (folder / "cover-letter.md")
    if md.exists() and "<<" in md.read_text(encoding="utf-8"):
        sys.exit(f"cover-letter.md in {folder.name} still contains << placeholders >> "
                 f"— finish the letter before building the packet.")
    import render_letter, build_dashboard
    print(" ", render_letter.render(folder, profile))
    build_dashboard.build()
    print("  dashboard refreshed -> applications/DASHBOARD.html")


def main():
    profile = cfg.load()
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    fl = sub.add_parser("from-lead"); fl.add_argument("index", type=int)
    nw = sub.add_parser("new")
    for f in ("company", "role", "url"):
        nw.add_argument("--" + f, required=True)
    for f in ("location", "contact", "lang", "source"):
        nw.add_argument("--" + f, default="")
    tl = sub.add_parser("tailor"); tl.add_argument("folder"); tl.add_argument("objective")
    bd = sub.add_parser("build"); bd.add_argument("folder")
    a = ap.parse_args()

    if a.cmd == "list":
        leads = json.loads((ROOT / "data" / "leads.json").read_text(encoding="utf-8"))
        for i, L in enumerate(leads[:40]):
            tag = "NEW" if L.get("new") else "   "
            print(f"{i:3} [{L['score']}] {tag} {L['source'][:6]:6} "
                  f"{L['company'][:28]:28} {L['title'][:42]}")
    elif a.cmd == "from-lead":
        leads = json.loads((ROOT / "data" / "leads.json").read_text(encoding="utf-8"))
        L = leads[a.index]
        folder = scaffold(profile, L["company"], L["title"], L["url"],
                          L.get("location", ""), source=L["source"])
        print(f"scaffolded {folder.relative_to(ROOT)}\n"
              f"next: write cover-letter.md, then apply.py tailor / build")
    elif a.cmd == "new":
        folder = scaffold(profile, a.company, a.role, a.url, a.location,
                          a.contact, a.lang, a.source)
        print(f"scaffolded {folder.relative_to(ROOT)}")
    elif a.cmd == "tailor":
        ok = tailor(Path(a.folder).resolve(), a.objective)
        print("tailored cv.tex + compiled" if ok else "tailor: tectonic FAILED")
    elif a.cmd == "build":
        build(Path(a.folder).resolve(), profile)


if __name__ == "__main__":
    main()
