#!/usr/bin/env python3
"""
config.py — loads the user layer (config/profile.yml) for every Job-OS tool.

The profile is the ONE file that personalizes the whole system. It is gitignored
and never leaves your machine (see DATA_CONTRACT.md).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE_PATH = ROOT / "config" / "profile.yml"
EXAMPLE_PATH = ROOT / "config" / "profile.example.yml"

_MISSING = f"""
╭──────────────────────────────────────────────────────────────╮
│  Job-OS is not personalized yet.                             │
│                                                              │
│  1.  cp config/profile.example.yml config/profile.yml       │
│  2.  edit config/profile.yml  (it stays on your machine)    │
│  3.  re-run this command                                     │
╰──────────────────────────────────────────────────────────────╯
"""


def load() -> dict:
    """Load config/profile.yml, with a friendly error if it's missing."""
    if not PROFILE_PATH.exists():
        sys.exit(_MISSING)
    try:
        import yaml
    except ImportError:
        sys.exit("PyYAML is required:  pip install -r requirements.txt")
    with open(PROFILE_PATH, encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    for key in ("name", "email"):
        if not data.get(key):
            sys.exit(f"config/profile.yml is missing required field: {key!r}")
    return data


def get(profile: dict, path: str, default=None):
    """Dotted-path getter: get(p, 'search.keywords', [])."""
    node = profile
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node
