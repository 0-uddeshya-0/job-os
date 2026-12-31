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
  thejobsapi      opt-in daily sample of US postings.

Adding a provider = one function that returns [ _norm(...) ] and one entry in
PROVIDERS. See CONTRIBUTING notes in README.

Normalized lead schema:
  {source, title, company, location, url, posted, description}
"""
import datetime as dt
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


def thejobsapi(keywords, cities, since_days=30, **_):
    """Opt-in daily US sample. Keep search terms and location filters local."""
    terms = [kw.strip().casefold() for kw in keywords if kw.strip()]
    places = {city.strip().casefold() for city in cities if city.strip()}
    today = dt.datetime.now(dt.timezone.utc).date()
    cutoff = (today - dt.timedelta(days=since_days)).isoformat() if since_days else ""
    out, cursors = [], set()
    params = {"limit": 100}
    for _ in range(5):  # 500 jobs, 100 per page
        page = _json("https://api.thejobsapi.com/v1/demo/jobs?" + urllib.parse.urlencode(params))
        for job in page["jobs"]:
            title = (job.get("title") or "").strip()
            url = (job.get("url") or "").strip()
            posted = (job.get("posted_at") or "")[:10]
            if not url.startswith(("https://", "http://")) or not urllib.parse.urlsplit(url).netloc:
                continue
            if posted < cutoff:
                continue
            if not any(term in title.casefold() for term in terms):
                continue
            locations = job.get("locations") or []
            names = {loc[key].casefold() for loc in locations
                     for key in ("city", "label") if loc.get(key)}
            if "us" not in places and not places.intersection(names):
                continue
            labels = "; ".join(loc["label"] for loc in locations if loc.get("label"))
            out.append(_norm("thejobsapi", title, job.get("organization"), labels or "US",
                             url, posted, job.get("description_text")))
        cursor = page.get("next_cursor")
        if not cursor:
            return out
        if cursor in cursors:
            raise ValueError("The Jobs API returned a repeated cursor")
        cursors.add(cursor)
        params["cursor"] = cursor
    raise ValueError("The Jobs API sample exceeded five pages")


PROVIDERS = {
    "arbeitsagentur": arbeitsagentur,
    "remoteok": remoteok,
    "remotive": remotive,
    "thejobsapi": thejobsapi,
}

DEFAULT_PROVIDERS = [name for name in PROVIDERS if name != "thejobsapi"]
