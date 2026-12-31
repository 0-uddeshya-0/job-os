<div align="center">

# ⚡ Job-OS

### An agent-native operating system for your job search.

*Companies screen you with AI. Job-OS puts an AI on **your** side of the table.*

[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-2E6E6E)](LICENSE)
[![Agent-native](https://img.shields.io/badge/agent--native-Claude%20Code%20ready-D97706)](CLAUDE.md)
[![Dependencies](https://img.shields.io/badge/deps-3%20packages-1e7d34)](requirements.txt)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-1357b6)](#-contributing)

**Discover** jobs from official public APIs · **Triage** them against your *genuine* skills ·
**Package** a tailored CV + cover letter into one PDF · **Track** everything on one dashboard ·
**Follow up** on schedule — while your personal data never leaves your machine.

<sub>Born inside a real job search: 200+ applications tracked, 20+ tailored packets built in a single day,
every pattern in this repo battle-tested before it was published.</sub>

</div>

---

## Why this exists

Job hunting in 2026 is asymmetric warfare. Employers run ATS filters, keyword scanners and
AI screeners. You run… twelve browser tabs, a stale spreadsheet, and a cover letter you
keep re-editing at 1 a.m.

Job-OS closes the gap with three opinions most job tools won't commit to:

1. **Honesty is the strategy, not a constraint.** The matcher separates what you *have*
   from what you're *learning* from what you *genuinely lack* — and the letters say so.
   Admitted gaps outperform discovered lies.
2. **Files beat platforms.** Every application is a self-contained folder with a JSON
   manifest. No accounts, no server, no lock-in — `grep` is your query language.
3. **Agents should do the boring 90%.** Open this folder in an AI coding agent
   ([`CLAUDE.md`](CLAUDE.md) is the built-in brief) and say *"find me jobs"* — the agent
   runs the whole pipeline and stops exactly where a human belongs: the Submit button.

## The pipeline

```mermaid
flowchart LR
    A["🔎 discover.py<br/>arbeitsagentur · remoteok · remotive<br/>+ your own providers"] --> B["data/leads.json<br/>deduped · scored · vs. history"]
    B --> C["🎯 tailor.py<br/>HITS · SURFACE · LEARNING<br/>· GENUINE GAPS"]
    C --> D["📦 apply.py<br/>folder + tailored cv.tex<br/>+ letter scaffold"]
    D --> E["📄 render_letter.py<br/>letter.md → PDF →<br/>ONE application.pdf"]
    E --> F["📊 DASHBOARD.html<br/>+ registry.json"]
    F --> G["⏰ status.py + followup.py<br/>applied → interview → offer"]
    G -.->|"dedupe next run"| A
```

## What you get

| | Feature | The point |
|---|---|---|
| 🔎 | **Multi-source discovery** | One command hits Germany's federal job API + global remote boards, merges, dedupes against everything you've ever applied to, and ranks by fit |
| 🎯 | **The honesty engine** | `tailor.py` reads the JD *and your CV PDF* and tells you what to surface and what never to fake — with dealbreaker flags (language level, full-time, sales…) you define |
| 📦 | **One-shot packaging** | Scaffold → tailored CV (LaTeX, auto-injected profile line) → cover letter → **one merged `application.pdf`** — the single attachment recruiters actually want |
| 📊 | **Single pane of glass** | A zero-dependency HTML dashboard: every application, status, contact, packet and apply link. Filter, sort, done |
| ⏰ | **Follow-up cadence** | 7-day and 14-day nudge scheduling per application — the part everyone forgets and the part that converts |
| 🤖 | **Agent-native** | `CLAUDE.md` turns any AI coding agent into your personal job agent with your rules baked in |
| 🔒 | **Privacy by construction** | A hard [data contract](DATA_CONTRACT.md): your profile, CV and applications are gitignored user-layer. Fork it, push it — your data stays home |

## Quickstart

```bash
git clone https://github.com/0-uddeshya-0/job-os && cd job-os
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # 3 packages
brew install tectonic                    # LaTeX engine (Linux: see tectonic docs)

# 1 · Personalize — the ONE file that makes it yours (gitignored)
cp config/profile.example.yml config/profile.yml && $EDITOR config/profile.yml

# 2 · Your CV
cp cv/master-cv.example.tex cv/master-cv.tex && $EDITOR cv/master-cv.tex
(cd cv && tectonic master-cv.tex)

# 3 · Run the loop
python tools/discover.py --since 30 --top 40   # find jobs
python tools/apply.py from-lead 3              # scaffold one
$EDITOR applications/<folder>/cover-letter.md  # write the letter (or let your agent)
python tools/apply.py tailor applications/<folder> "One truthful profile line"
python tools/apply.py build  applications/<folder>   # → application.pdf + dashboard
python tools/status.py set <folder> applied          # after YOU hit submit
python tools/followup.py                             # who to nudge today
```

> **🤖 The agent way:** open this folder in [Claude Code](https://claude.com/claude-code)
> and say *"find me jobs"*. The agent reads [`CLAUDE.md`](CLAUDE.md) + your profile and
> drives every step above — honestly, and never past the Submit button.

## The honest automation ceiling

Most "auto-apply" tools promise magic and deliver spam. Job-OS documents exactly where
the machine stops — because that's where it *should* stop:

| Step | Who does it |
|---|---|
| Discovery, dedupe, scoring, triage | ✅ automated |
| Tailored CV + letter + merged PDF packet | ✅ automated |
| Dashboard, status, follow-up scheduling | ✅ automated |
| Draft outreach/application emails | ✅ automated (as drafts) |
| Portal logins, CAPTCHAs, file-upload dialogs | 🙋 you |
| **The final Submit / Send** | 🙋 **you — always** |

Auto-submitting would get your accounts flagged, violate portal ToS, and send things you
never reviewed. The last click is a feature.

## Personalize everything

One YAML file drives the whole system — [`config/profile.example.yml`](config/profile.example.yml):

```yaml
name: Alex Example
honesty_note: "My German is B1 and improving; I work fluently in English."
skills_have:      [python, sql, docker, fastapi, llm, ...]   # only what's TRUE
skills_learning:  [pandas, numpy]                            # framed as basic
dealbreakers:
  "language above my level": ["\\bc1\\b", "\\bc2\\b"]
search:
  keywords: ["Werkstudent Data Science", "Working Student AI"]
  cities:   ["Berlin", "München"]
```

## Try a US search

After setting up your profile, run:

```bash
python tools/discover.py --provider thejobsapi --was engineer --wo US
```

The [Jobs API demo feed](https://api.thejobsapi.com/v1/demo/jobs?limit=3) is a shared
sample of 500 US postings refreshed daily. It needs no key. The default search skips it.
Job-OS matches title keywords locally. Use `--wo Seattle` for an exact city match or
`--wo "Seattle, WA"` for a location label, including secondary worksites. Radius search
doesn't apply to this feed. Check `data/leads.json` for all matches, including
those below the terminal shortlist score. An empty result only describes the current sample.

## Add a job source (~30 lines)

Providers are plain functions — the contract (adapted from career-ops) is one normalized
lead list:

```python
# tools/providers.py
def my_board(keywords, cities, **_):
    data = _json("https://example.com/api/jobs?q=...")
    return [_norm("my_board", j["title"], j["company"], j["city"], j["url"])
            for j in data]
PROVIDERS["my_board"] = my_board
```

`discover.py` picks it up automatically: merge, dedupe, score, funnel.

## Roadmap

- [ ] ATS-API providers (Greenhouse / Lever / Ashby boards for target companies)
- [ ] Scheduled discovery (cron) with new-lead notifications
- [ ] `voice-dna.md` — codify your writing voice as a letter-quality guardrail
- [ ] Assisted portal filling via browser agents (stopping at Submit, always)
- [ ] More regions: national job-board providers beyond Germany

## 🤝 Contributing

PRs welcome — especially **new providers** (public APIs only; scraping behind logins is
out of scope by design) and **regional adaptations**. Keep the two house rules: the data
contract is sacred, and nothing may ever inflate a user's skills.

## Credits

- [santifer/career-ops](https://github.com/santifer/career-ops) (MIT) — the provider
  contract, data contract, status normalization and follow-up cadence patterns were
  adapted from this excellent project.
- [Bundesagentur für Arbeit](https://www.arbeitsagentur.de) public Jobsuche API ·
  [RemoteOK](https://remoteok.com) · [Remotive](https://remotive.com)
- Built in the field with [Claude Code](https://claude.com/claude-code).

<div align="center">

**If Job-OS saves you one 1 a.m. cover-letter rewrite, star it ⭐ — it helps others find it.**

[![Star History Chart](https://api.star-history.com/svg?repos=0-uddeshya-0/job-os&type=Date)](https://star-history.com/#0-uddeshya-0/job-os&Date)

<sub>MIT © [Uddeshya Singh](https://github.com/0-uddeshya-0)</sub>

</div>
