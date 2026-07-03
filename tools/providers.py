#!/usr/bin/env python3
"""
providers.py — pluggable job-source providers for Job-OS discovery.

Provider contract (adapted from santifer/career-ops, MIT): each provider is a
function that returns a list of NORMALIZED leads; the orchestrator
(discover.py) merges, dedupes (by url) and scores them.

All built-in sources are legitimate PUBLIC APIs — no auth-walled scraping:

  arbeitsagentur  Bundesagentur für Arbeit (German federal job board).
                  The single biggest German aggregator; covers most employers.
  remoteok        remoteok.com/api  — global remote jobs, English-first.
  remotive        remotive.com/api  — global remote jobs, English-first.

Adding a provider = one function that returns [ _norm(...) ] and one entry in
PROVIDERS. See CONTRIBUTING notes in README.

Normalized lead schema:
  {source, title, company, location, url, posted, description}
"""
import json
import re
import ssl
import urllib.parse
import urllib.request

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # public read-only APIs; degrade gracefully
    CTX = ssl._create_unverified_context()

UA = "job-os/1.0 (+https://github.com/0-uddeshya-0/job-os; personal job search)"


def _json(url, headers=None, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _norm(source, title, company, location, url, posted="", description=""):
    return {
        "source": source,
        "title": (title or "").strip(),
        "company": (company or "").strip(),
        "location": (location or "").strip(),
        "url": (url or "").strip(),
        "posted": posted or "",
        "description": (description or "")[:400],
    }


# Relevance gate for the global remote feeds (which return everything).
RELEVANT = re.compile(
    r"\b(ai|ml|machine learning|deep learning|data|python|nlp|llm|genai|"
    r"analytics|automation|backend|software|engineer|developer)\b", re.I)

# ────────────────────────────────────────────────────── arbeitsagentur
AA_API = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service/pc/v4/jobs"


def arbeitsagentur(keywords, cities, radius_km=40, size=25, since_days=30, **_):
    """German federal job board — official public API (client key is public)."""
    out = []
    for kw in keywords:
        for city in cities:
            params = {"was": kw, "wo": city, "umkreis": radius_km,
                      "size": size, "page": 1}
            if since_days:
                params["veroeffentlichtseit"] = since_days
            try:
                data = _json(AA_API + "?" + urllib.parse.urlencode(params),
                             {"X-API-Key": "jobboerse-jobsuche"})
            except Exception:
                continue
            for j in (data.get("stellenangebote") or []):
                o = j.get("arbeitsort", {}) or {}
                ref = j.get("refnr", "")
                out.append(_norm(
                    "arbeitsagentur",
                    j.get("titel") or j.get("beruf"),
                    j.get("arbeitgeber"),
                    ", ".join(x for x in [o.get("ort"), o.get("region")] if x),
                    f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{ref}" if ref else "",
                    j.get("aktuelleVeroeffentlichungsdatum", "")))
    return out


# ────────────────────────────────────────────────────────── remoteok
def remoteok(remote_keywords=None, **_):
    try:
        data = _json("https://remoteok.com/api")
    except Exception:
        return []
    out = []
    for j in (data[1:] if isinstance(data, list) else []):  # [0] is metadata
        title = (j.get("position") or "").strip()
        url = (j.get("url") or "").strip()
        if not title or not url.startswith("http"):
            continue
        tags = " ".join(j.get("tags", []) or [])
        if not RELEVANT.search(title + " " + tags):
            continue
        out.append(_norm("remoteok", title, j.get("company") or "RemoteOK",
                         j.get("location") or "Remote", url,
                         (j.get("date") or "")[:10], tags))
    return out


# ────────────────────────────────────────────────────────── remotive
def remotive(remote_keywords=None, **_):
    out, seen = [], set()
    for q in (remote_keywords or ["machine learning", "data", "python"]):
        try:
            data = _json("https://remotive.com/api/remote-jobs?" +
                         urllib.parse.urlencode({"search": q, "limit": 30}))
        except Exception:
            continue
        for j in (data.get("jobs") or []):
            url = (j.get("url") or "").strip()
            if not url or url in seen:
                continue
            seen.add(url)
            out.append(_norm("remotive", j.get("title"), j.get("company_name"),
                             j.get("candidate_required_location") or "Remote",
                             url, (j.get("publication_date") or "")[:10]))
    return out


PROVIDERS = {
    "arbeitsagentur": arbeitsagentur,
    "remoteok": remoteok,
    "remotive": remotive,
}
