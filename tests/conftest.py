from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# A developer's local .env (git-ignored, may hold a real key) must never reach the tests.
os.environ["KUZEYQA_NO_DOTENV"] = "1"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _db_path() -> Path:
    """The dev DB lives in eval/data/ (shipped) and is mirrored in case/ during development."""
    for candidate in (ROOT / "eval" / "data" / "ecommerce_dev.db", ROOT / "case" / "ecommerce_dev.db"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("ecommerce_dev.db not found under eval/data/ or case/")


DB_PATH = _db_path()


@pytest.fixture(scope="session")
def db_path() -> str:
    return str(DB_PATH)


@pytest.fixture(scope="session")
def db(db_path: str):
    from kuzeyqa.guard import Database

    database = Database(db_path)
    yield database
    database.close()


@pytest.fixture()
def fresh_db(db_path: str):
    from kuzeyqa.guard import Database

    database = Database(db_path)
    yield database
    database.close()
