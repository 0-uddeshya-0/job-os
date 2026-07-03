#!/usr/bin/env python3
"""
render_letter.py — cover-letter.md ➜ cover-letter.pdf ➜ application.pdf

Kills the worst friction in job applications: for every application folder it
1. extracts the real letter from cover-letter.md (drops the **title** header
   and any ">" triage notes — those are internal, never printed),
2. converts markdown to LaTeX (bold, bullets, umlauts, smart punctuation),
3. compiles cover-letter.pdf with tectonic (XeLaTeX → native UTF-8),
4. merges cover-letter.pdf + cv.pdf into ONE application.pdf — the single
   attachment you send.

Sender identity comes from config/profile.yml.

Usage:
  python tools/render_letter.py applications/<folder>   # one application
  python tools/render_letter.py --all                   # every folder
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg
from pypdf import PdfWriter, PdfReader

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "applications"

# Unicode -> LaTeX-safe. (Umlauts ä ö ü ß render natively under XeTeX.)
UNI = {
    "„": "``", "“": "''", "”": "''", "‚": "`", "‘": "`", "’": "'",
    "—": "---", "–": "--", "−": "-", "·": r"$\cdot$", "•": r"$\bullet$",
    "€": r"\,EUR", "→": r"$\rightarrow$", "≥": r"$\geq$", "≤": r"$\leq$",
    "…": r"\ldots{}", "⚠": "", "ℹ": "", "✓": "", "⭐": "", "🥇": "",
}


def esc(seg: str) -> str:
    seg = (seg.replace("&", r"\&").replace("%", r"\%").replace("$", r"\$")
              .replace("#", r"\#").replace("_", r"\_")
              .replace("~", r"\textasciitilde{}")
              .replace("^", r"\textasciicircum{}"))
    for k, v in UNI.items():
        seg = seg.replace(k, v)
    return seg


def inline(s: str) -> str:
    """Markdown inline -> LaTeX: **bold** handled, everything else escaped."""
    out, i = [], 0
    for m in re.finditer(r"\*\*(.+?)\*\*", s):
        out.append(esc(s[i:m.start()]))
        out.append(r"\textbf{" + esc(m.group(1)) + "}")
        i = m.end()
    out.append(esc(s[i:]))
    return "".join(out)


def extract_letter(md: str) -> str:
    lines = [l for l in md.splitlines() if not l.lstrip().startswith(">")]
    gi = next((i for i, l in enumerate(lines) if re.match(
        r"^(Sehr geehrte|Dear|Hallo|Hi |Liebe|Guten Tag|To whom)", l.strip())), None)
    if gi is None:  # fallback: drop a leading **bold** title block
        gi = next((i for i, l in enumerate(lines)
                   if l.strip() and not l.lstrip().startswith("**")), 0)
    return "\n".join(lines[gi:]).strip()


def build_body(text: str) -> str:
    paras, out = re.split(r"\n\s*\n", text.strip()), []
    for p in paras:
        lines = [l.rstrip() for l in p.splitlines() if l.strip()]
        if not lines:
            continue
        if all(l.lstrip().startswith(("- ", "* ")) for l in lines):
            items = "\n".join(r"  \item " + inline(l.lstrip()[2:]) for l in lines)
            out.append("\\begin{itemize}[leftmargin=1.2em,itemsep=2pt,topsep=2pt]\n"
                       + items + "\n\\end{itemize}")
        elif len(lines) > 1:  # multi-line block (signature) -> hard breaks
            out.append(" \\\\\n".join(inline(l) for l in lines))
        else:
            out.append(inline(lines[0]))
    return "\n\n".join(out)


TEMPLATE = r"""\documentclass[11pt,a4paper]{article}
\usepackage[margin=2.2cm]{geometry}
\usepackage{fontspec}
\usepackage[dvipsnames]{xcolor}
\usepackage{enumitem}
\definecolor{accent}{HTML}{2E6E6E}
\definecolor{muted}{HTML}{5A5A5A}
\setlength{\parindent}{0pt}\setlength{\parskip}{7pt}
\usepackage[colorlinks=true,urlcolor=accent]{hyperref}
\pagestyle{empty}
\begin{document}
{\LARGE\bfseries %(name)s}\par\vspace{2pt}
{\small\color{muted} %(contact)s}\par
{\small\color{muted} %(links)s}\par
\vspace{4pt}{\color{accent}\hrule height 1pt}\vspace{10pt}
%(body)s
\end{document}
"""


def render(folder: Path, profile: dict) -> str:
    md_path = folder / "cover-letter.md"
    if not md_path.exists():
        return f"skip  {folder.name} (no cover-letter.md)"
    links = profile.get("links", {}) or {}
    contact = esc(" · ".join(x for x in [profile.get("email", ""),
                                         profile.get("phone", ""),
                                         profile.get("location", "")] if x))
    linkline = esc(" · ".join(v for v in links.values() if v))
    body = build_body(extract_letter(md_path.read_text(encoding="utf-8")))
    tex = TEMPLATE % {"name": esc(profile["name"]), "contact": contact,
                      "links": linkline, "body": body}
    (folder / "cover-letter.tex").write_text(tex, encoding="utf-8")
    r = subprocess.run(["tectonic", "cover-letter.tex"], cwd=folder,
                       capture_output=True, text=True)
    if r.returncode != 0:
        return f"FAIL  {folder.name} — tectonic error:\n{r.stderr[-600:]}"
    w = PdfWriter()
    for pdf in [folder / "cover-letter.pdf", folder / "cv.pdf"]:
        if pdf.exists():
            for pg in PdfReader(str(pdf)).pages:
                w.add_page(pg)
    with open(folder / "application.pdf", "wb") as fh:
        w.write(fh)
    n = len(PdfReader(str(folder / "application.pdf")).pages)
    return f"ok    {folder.name} -> cover-letter.pdf + application.pdf ({n} pages)"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    profile = cfg.load()
    if sys.argv[1] == "--all":
        folders = sorted(p.parent for p in APPS.glob("*/cover-letter.md"))
    else:
        folders = [Path(sys.argv[1]).resolve()]
    for f in folders:
        print(render(f, profile))


if __name__ == "__main__":
    main()
