"""Shared pytest fixtures + env wiring for the Quill backend test suite.

We load `backend/.env` and `frontend/.env` so e2e tests that read
`REACT_APP_BACKEND_URL` / `MONGO_URL` / `DB_NAME` work without the
caller having to `export` shell vars first.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Make `backend/` importable so tests can `from services import sub_poller`.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Load backend env first (MONGO_URL, DB_NAME, RESEND_API_KEY, …)
BACKEND_ENV = Path(__file__).resolve().parents[1] / ".env"
if BACKEND_ENV.exists():
    load_dotenv(BACKEND_ENV, override=False)

# Then load frontend env (REACT_APP_BACKEND_URL) — but don't override
# anything the backend env already set.
FRONTEND_ENV = Path(__file__).resolve().parents[2] / "frontend" / ".env"
if FRONTEND_ENV.exists():
    load_dotenv(FRONTEND_ENV, override=False)
