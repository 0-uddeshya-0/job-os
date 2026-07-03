#!/usr/bin/env python3
"""
build_dashboard.py — the Job-OS single pane of glass.

Scans every applications/<folder>, derives/updates a per-folder manifest.json
(the source of truth for one application), aggregates them into
data/registry.json, flags duplicate/incomplete folders, and renders a
self-contained applications/DASHBOARD.html:

  · one row per application: company, role, language flag, fit, status
  · clickable links to the merged application.pdf and the apply URL
  · a live filter box + sortable columns — zero build step, zero server

Status lives in each manifest.json and PERSISTS across rebuilds.

Run:  python tools/build_dashboard.py
"""
import datetime as dt
import html
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "applications"
DATA = ROOT / "data"; DATA.mkdir(exist_ok=True)
LOGS = ROOT / "logs"; LOGS.mkdir(exist_ok=True)


def parse_job(txt: str) -> dict:
    lines = [l for l in txt.splitlines() if l.strip()]
    first = lines[0] if lines else ""
    role, company, location = first, "", ""
    if " — " in first:
        role, rest = first.split(" — ", 1)
        for sep in (" · ", ", "):
            if sep in rest:
                company, location = rest.split(sep, 1)
                break
        else:
            company = rest
    blob = "\n".join(lines)
    m = re.search(r"Apply:\s*(\S+)", blob)
    url = m.group(1) if m else ""
    m = re.search(r"Contact:\s*(.+)", blob)
    contact = m.group(1).strip() if m else ""
    m = re.search(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}", contact)
    email = m.group(0) if m else ""
    lang = "?"
    lm = re.search(r"Language:\s*(.+)", blob)
    ltext = (lm.group(1) if lm else "").lower()
    if "c2" in ltext: lang = "C2"
    elif "c1" in ltext: lang = "C1"
    elif re.search(r"\bb2\b|fluent|fließend|sehr gut", ltext): lang = "B2+"
    elif re.search(r"\bb1\b", ltext): lang = "B1"
    elif re.search(r"english|none|no explicit", ltext): lang = "EN/none"
    m = re.search(r"(?:Fit|Verdict)[^\n:]*:\s*([A-Za-z\- ]+)", blob)
    fit = m.group(1).strip().split(".")[0][:18] if m else ""
    return {"role": role.strip(), "company": company.strip(),
            "location": location.strip(), "url": url, "contact": contact,
            "contact_email": email, "language_flag": lang, "fit": fit}


def norm_company(c: str) -> str:
    return re.sub(r"\b(gmbh|ag|se|kg|co|ohg|inc|llc|ltd|group)\b", "",
                  c.lower()).strip(" .&-")


def build():
    records = []
    for jt in sorted(APPS.glob("*/job.txt")):
        folder = jt.parent
        man_path = folder / "manifest.json"
        man = json.loads(man_path.read_text(encoding="utf-8")) if man_path.exists() else {}
        parsed = parse_job(jt.read_text(encoding="utf-8", errors="ignore"))
        files = {k: (folder / v).exists() for k, v in
                 {"cv": "cv.pdf", "letter": "cover-letter.pdf",
                  "application": "application.pdf"}.items()}
        man.update({"id": folder.name, **parsed, "files": files})
        man.setdefault("status", "ready_apply" if files["application"] else "prepped")
        man.setdefault("draft_id", "")
        man.setdefault("applied_date", "")
        man.setdefault("notes", "")
        man_path.write_text(json.dumps(man, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        records.append(man)

    cc = Counter(norm_company(r["company"] or r["id"]) for r in records)
    for r in records:
        r["dup"] = cc[norm_company(r["company"] or r["id"])] > 1
        r["incomplete"] = not r["files"]["cv"]

    records.sort(key=lambda r: (r["status"] != "draft_ready", r["company"].lower()))
    DATA.joinpath("registry.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    render_html(records)
    with LOGS.joinpath("dashboard.log").open("a", encoding="utf-8") as fh:
        fh.write(f"{dt.datetime.now().isoformat(timespec='seconds')}  "
                 f"built: {len(records)} apps\n")
    return records


BADGE = {"C2": "#b3261e", "C1": "#b3261e", "B2+": "#c77700", "B1": "#c77700",
         "EN/none": "#1e7d34", "?": "#5a5a5a"}
ST = {"draft_ready": "#1e7d34", "ready_apply": "#1357b6", "prepped": "#5a5a5a",
      "applied": "#6a1b9a", "in_review": "#6a1b9a", "interview": "#0a7e8c",
      "offer": "#1e7d34", "rejected": "#8a8a8a", "withdrawn": "#8a8a8a",
      "ghosted": "#8a8a8a"}


def render_html(records):
    n = len(records)
    applied = sum(r["status"] in ("applied", "in_review", "interview") for r in records)
    rows = []
    for r in records:
        appf = APPS / r["id"] / "application.pdf"
        applink = (f'<a href="{html.escape(r["url"])}" target="_blank">apply ↗</a>'
                   if r["url"] else "—")
        pdflink = (f'<a href="file://{appf}" target="_blank">application.pdf</a>'
                   if appf.exists() else "—")
        lb = BADGE.get(r["language_flag"], "#5a5a5a")
        sb = ST.get(r["status"], "#5a5a5a")
        flags = []
        if r["dup"]: flags.append('<span class="warn">DUP</span>')
        if r["incomplete"]: flags.append('<span class="warn">no&nbsp;CV</span>')
        rows.append(f"""<tr>
<td><b>{html.escape(r['company'] or r['id'])}</b> {' '.join(flags)}<br>
<span class="role">{html.escape(r['role'][:70])}</span></td>
<td>{html.escape(r['location'][:22])}</td>
<td><span class="badge" style="background:{lb}">{html.escape(r['language_flag'])}</span></td>
<td>{html.escape(r['fit'])}</td>
<td><span class="badge" style="background:{sb}">{html.escape(r['status'])}</span></td>
<td>{html.escape(r['contact_email'] or '—')}</td>
<td>{pdflink}</td><td>{applink}</td></tr>""")
    built = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    doc = f"""<!doctype html><meta charset="utf-8"><title>Job-OS Dashboard</title>
<style>
 body{{font:14px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;margin:24px;color:#1b1b1b}}
 h1{{margin:0 0 2px}} .sub{{color:#5a5a5a;margin-bottom:16px}}
 .cards{{display:flex;gap:12px;margin:14px 0}}
 .card{{background:#f4f6f6;border-radius:10px;padding:10px 16px}}
 .card b{{font-size:22px;color:#2E6E6E}}
 input{{padding:7px 10px;width:260px;border:1px solid #ccc;border-radius:8px;margin-bottom:10px}}
 table{{border-collapse:collapse;width:100%}}
 th,td{{padding:7px 9px;border-bottom:1px solid #e6e6e6;text-align:left;vertical-align:top}}
 th{{background:#2E6E6E;color:#fff;position:sticky;top:0;cursor:pointer}}
 .role{{color:#666;font-size:12px}}
 .badge{{color:#fff;padding:1px 7px;border-radius:9px;font-size:11px;white-space:nowrap}}
 .warn{{background:#b3261e;color:#fff;padding:0 5px;border-radius:5px;font-size:10px}}
 a{{color:#1357b6;text-decoration:none}}
</style>
<h1>Job-OS Dashboard</h1>
<div class="sub">{n} applications · built {built} · state lives in each manifest.json</div>
<div class="cards">
 <div class="card"><b>{n}</b><br>applications</div>
 <div class="card"><b>{applied}</b><br>applied / in play</div>
 <div class="card"><b>{sum(r['files']['application'] for r in records)}</b><br>packets ready</div>
</div>
<input id="q" placeholder="filter… (company, role, status)" onkeyup="flt()">
<table id="t"><thead><tr>
<th>Company / Role</th><th>Loc</th><th>Lang</th><th>Fit</th><th>Status</th>
<th>Contact</th><th>Packet</th><th>Apply</th>
</tr></thead><tbody>
{''.join(rows)}
</tbody></table>
<script>
function flt(){{let q=document.getElementById('q').value.toLowerCase();
 for(let tr of document.querySelectorAll('#t tbody tr'))
  tr.style.display=tr.innerText.toLowerCase().includes(q)?'':'none';}}
document.querySelectorAll('#t th').forEach((th,i)=>th.onclick=()=>{{
 let tb=th.closest('table').tBodies[0],rows=[...tb.rows];
 rows.sort((a,b)=>a.cells[i].innerText.localeCompare(b.cells[i].innerText));
 rows.forEach(r=>tb.appendChild(r));}});
</script>"""
    (APPS / "DASHBOARD.html").write_text(doc, encoding="utf-8")


if __name__ == "__main__":
    recs = build()
    print(f"Dashboard built: applications/DASHBOARD.html  ({len(recs)} apps)")
    dups = sorted({r['company'] or r['id'] for r in recs if r['dup']})
    if dups:
        print("  duplicate-company groups:", ", ".join(dups))
