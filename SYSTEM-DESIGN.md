# Job-OS — System Design

Goal: turn a job hunt from "a pile of tabs, half-finished drafts and a
spreadsheet you stopped updating" into a **pipeline** — discovery, matching,
tailoring and packaging fully automated; one consistent, logged store; a
human (you) doing only what is genuinely yours: the final click.

## Architecture

```
                  ┌──────────────────────────────────────────────┐
 SOURCES          │  arbeitsagentur API   remoteok    remotive   │   providers.py
 (discovery)      │  + anything you add (provider contract)      │
                  └──────────────────┬───────────────────────────┘
                                     ▼  normalize · dedupe (by url + vs registry) · score
 TRIAGE           data/leads.json  ──── tailor.py: hits / surface / learning / GENUINE GAPS
                                     ▼  you (or your agent) pick the keepers
 PACKAGING        applications/<company_role>/
                    job.txt · cv.tex → cv.pdf (tailored) · cover-letter.md
                    → render_letter.py → cover-letter.pdf + application.pdf   ← ONE attachment
                    · manifest.json  (per-application source of truth)
                                     ▼  aggregate
 STATE / ACCESS   data/registry.json  +  applications/DASHBOARD.html  (one screen)
 CADENCE          status.py (pipeline states)  ·  followup.py (who to nudge today)
 LOGGING          logs/*.log — every tool appends
```

## Design decisions (and the honest reasons)

**Official public APIs, not scraping.** The Bundesagentur für Arbeit API is
Germany's biggest job index and it's free and official. RemoteOK/Remotive have
public feeds. Auth-walled scraping (LinkedIn et al.) breaks ToS, breaks
silently, and gets accounts banned — so it's out of scope by design.

**Files, not a database.** Every application is a self-contained folder;
state is a JSON manifest. Any agent (or human) can read, grep and edit it.
No server, no migrations, nothing to break.

**The honesty engine is the core, not a feature.** `tailor.py` splits every
JD into *what you have / what to surface / what you're learning / what you
genuinely lack* — and the scaffolds carry that split into the letters. ATS
filters punish discovered lies far harder than admitted gaps.

**One attachment.** The single worst friction in email applications is
assembling letter + CV. `render_letter.py` compiles the letter to PDF and
merges it with the tailored CV into one `application.pdf`.

**The automation ceiling is documented, not hidden.** Portal logins, CAPTCHAs,
uploads and the final Submit are yours. Everything up to that point is the
machine's. Tools and docs say so explicitly.

## Provider contract (add your own source in ~30 lines)
A provider is one function in `tools/providers.py`:
```python
def my_board(keywords, cities, **_):
    ...fetch a public API/feed...
    return [_norm("my_board", title, company, location, url, posted)]
PROVIDERS["my_board"] = my_board
```
`discover.py` handles merge, dedupe, scoring and the funnel automatically.

## Credits
Provider contract, data contract, status normalization and follow-up cadence
are patterns adapted (reimplemented in Python) from
[santifer/career-ops](https://github.com/santifer/career-ops) (MIT).
