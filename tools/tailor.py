#!/usr/bin/env python3
"""
tailor.py — per-job CV match analyzer. The honesty engine.

Reads a job posting (plain text) and your CV (PDF), then reports — honestly:

  HITS           keywords the JD wants that your CV already shows
  SURFACE THESE  keywords the JD wants, you genuinely have (per your profile),
                 but the CV omits  -> add them to the tailored CV
  LEARNING       you know the basics only — mention honestly, never inflate
  GENUINE GAPS   you do NOT have these -> never fake; address via honest
                 framing ("haven't used X in production; foundations from Y")

Your genuine skills come from config/profile.yml (skills_have / skills_learning).
Dealbreaker patterns come from profile.yml too (language level, full-time, …).

Usage:
    python tools/tailor.py path/to/job.txt              # uses cv/master-cv.pdf
    python tools/tailor.py path/to/job.txt other-cv.pdf
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CV = ROOT / "cv" / "master-cv.pdf"

# Terms a JD may demand that you may or may not have — kept broad so genuine
# gaps are DETECTED rather than silently missed. Extend freely.
EXTRA_LEXICON = {
    "machine learning", "pytorch", "tensorflow", "keras", "scikit-learn",
    "spark", "airflow", "kafka", "hadoop", "snowflake", "dbt", "etl", "elt",
    "kubernetes", "aws", "azure", "gcp", "terraform", "tableau", "power bi",
    "looker", "java", "c++", "c#", "go", "rust", "scala", "matlab", "django",
    "flask", "node.js", "graphql", "mongodb", "redis", "elasticsearch",
    "vue", "angular", "react", "typescript", "pandas", "numpy", "scrum",
    "kanban", "linux", "bash", "data analysis", "data visualization",
    "statistics", "computer vision", "langchain", "rag", "vector database",
    "huggingface", "openai", "anthropic", "llm", "nlp", "docker", "sql",
    "python", "fastapi", "rest api", "ci/cd", "git", "prompt engineering",
    "embeddings", "automation", "data pipeline",
}

# Lines WE generate when scaffolding job.txt files — excluded from the
# dealbreaker scan so your own annotations never trigger false flags.
ANNOTATION = re.compile(r"^\s*(fit|verdict|language|contact|apply|source|note|status|⚠|ℹ)\b.*:?", re.I)


def read_pdf(p: Path) -> str:
    from pypdf import PdfReader
    return "\n".join(pg.extract_text() or "" for pg in PdfReader(str(p)).pages)


def find_terms(text: str, lexicon) -> set:
    low = text.lower()
    return {t for t in lexicon
            if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", low)}


def detect_lang(text: str) -> str:
    de = sum(text.lower().count(w) for w in
             (" und ", " der ", " die ", " für ", " mit ", "wir ", "kenntnisse"))
    en = sum(text.lower().count(w) for w in
             (" and ", " the ", " for ", " with ", " we ", "skills"))
    return "DE" if de > en else "EN"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    profile = cfg.load()
    has = {s.lower() for s in profile.get("skills_have", [])}
    learning = {s.lower() for s in profile.get("skills_learning", [])}
    dealbreakers = profile.get("dealbreakers", {}) or {}
    lexicon = has | learning | {s.lower() for s in EXTRA_LEXICON}

    jd_path = Path(sys.argv[1])
    cv_path = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_CV
    if not cv_path.exists():
        sys.exit(f"No CV PDF at {cv_path} — compile your CV first "
                 f"(see cv/master-cv.example.tex).")
    jd_full = jd_path.read_text(encoding="utf-8", errors="ignore")
    # dealbreaker scan skips your own annotation lines (no false flags)
    jd_clean = "\n".join(l for l in jd_full.splitlines() if not ANNOTATION.match(l))
    cv = read_pdf(cv_path)

    jd_skills = find_terms(jd_full, lexicon)
    cv_skills = find_terms(cv, lexicon)

    hits = sorted(jd_skills & cv_skills)
    missing = jd_skills - cv_skills
    surface = sorted(m for m in missing if m in has)
    learn_gap = sorted(m for m in missing if m in learning)
    genuine = sorted(m for m in missing if m not in has | learning)

    total = len(jd_skills) or 1
    current = round(100 * len(hits) / total)
    achievable = round(100 * (len(hits) + len(surface) + 0.5 * len(learn_gap)) / total)

    flags = [name for name, pats in dealbreakers.items()
             if any(re.search(p, jd_clean.lower()) for p in pats)]

    print(f"\n=== JOB MATCH REPORT — {jd_path.name} ===")
    print(f"Posting language : {detect_lang(jd_full)}")
    print(f"Dealbreaker flags: {', '.join(flags) if flags else 'none detected'}")
    print(f"JD skills found  : {len(jd_skills)}")
    print(f"Match now        : {current}%   ->  achievable after tailoring: {achievable}%")
    print(f"\n  HITS ({len(hits)})            already in CV: {', '.join(hits) or '-'}")
    print(f"\n  SURFACE THESE ({len(surface)})   you have these, add to the tailored CV: "
          f"{', '.join(surface) or '-'}")
    if learn_gap:
        print(f"\n  LEARNING ({len(learn_gap)})         basics only — mention honestly: "
              f"{', '.join(learn_gap)}")
    print(f"\n  GENUINE GAPS ({len(genuine)})    NOT yours — never fake; address via "
          f"honest framing: {', '.join(genuine) or '-'}")
    if flags:
        print("\n  ⚠  Review dealbreakers before applying — may not be worth your time.")
    print()


if __name__ == "__main__":
    main()
