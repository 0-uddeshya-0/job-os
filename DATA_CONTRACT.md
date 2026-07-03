# Data Contract

(Pattern adapted from [santifer/career-ops](https://github.com/santifer/career-ops), MIT.)
Job-OS strictly separates **your data** (never committed, never auto-touched)
from **system logic** (safe to update). This is what makes one repo usable by
everyone without anyone's personal data ever leaking.

## User layer — gitignored, never overwritten by tooling
| Path | What it is |
|------|------------|
| `config/profile.yml` | Your identity, genuine skills, dealbreakers, targets |
| `profile/answers.md` | Your reusable application answers |
| `cv/master-cv.tex` / `cv/master-cv.pdf` | Your CV |
| `applications/<id>/manifest.json` | **Source of truth per application** — status, dates, notes |
| `applications/<id>/cover-letter.md`, `job.txt` | Your application content |
| `applications/job-board.csv` | Your historical tracker (optional) |

## Derived / system layer — safe to regenerate or update
| Path | Rebuilt by |
|------|-----------|
| `applications/<id>/cv.pdf`, `cover-letter.pdf`, `application.pdf`, `cv.tex` | `apply.py`, `render_letter.py` |
| `data/registry.json`, `data/leads.json`, `data/follow-ups.md` | `build_dashboard.py`, `discover.py`, `followup.py` |
| `applications/DASHBOARD.html` | `build_dashboard.py` |
| `logs/*` | every tool appends |
| `tools/*.py`, docs | system logic — update freely from upstream |

## The two rules
1. Tools may freely rebuild the derived layer; they must never silently
   overwrite the user layer. Status and notes live in `manifest.json` and
   **persist** across every rebuild.
2. `.gitignore` guarantees the user layer never reaches a remote. If you fork
   this repo, check `git status` before your first push — you should see
   **no** personal files staged.

## Status vocabulary (canonical, enforced by `status.py`)
`prepped → ready_apply / draft_ready → applied → in_review → interview → offer`
with terminal `rejected / withdrawn / ghosted`.
