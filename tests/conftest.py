"""Test-wide setup.

Fake Onshape keys when the machine has none. Measured 2026-12-17 on a fresh
clone with no `.env`, which is what a cloud session gets: 5 tests failed.
They build a client (`OnshapeApiClient.from_env`) only to be refused before
any request is sent, so the keys are never used. Real keys, from `.env` or
the environment, are left alone: `load_dotenv` does not override a variable
that is already set, so these are set only when neither exists.
"""

from __future__ import annotations

import os
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent

if not (_REPO / ".env").exists():
    for name in ("ONSHAPE_ACCESS_KEY", "ONSHAPE_SECRET_KEY"):
        os.environ.setdefault(name, "offline-test-key-not-real")
