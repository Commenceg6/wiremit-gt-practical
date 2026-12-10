"""Test setup.

The tests use a real PostgreSQL database, set by the DB_* environment
variables (defaults below suit a local test database). Before every test the
tables are dropped and recreated from schema.sql and seed.sql, so tests
never depend on each other. Never point these at a database you care about.
"""

import os
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "wiremit_test")
os.environ.setdefault("DB_USER", "wiremit")
os.environ.setdefault("DB_PASSWORD", "devpass")

from app.main import create_app, database_url  # noqa: E402  (needs the env vars above)

DB_DIR = Path(__file__).resolve().parent.parent / "db"


@pytest.fixture
def db():
    """A freshly seeded database, and a connection to it."""
    with psycopg.connect(database_url(), autocommit=True, row_factory=dict_row) as conn:
        conn.execute((DB_DIR / "schema.sql").read_text())
        conn.execute((DB_DIR / "seed.sql").read_text())
        yield conn


@pytest.fixture(scope="session")
def app_client():
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture
def client(app_client, db):
    return app_client
