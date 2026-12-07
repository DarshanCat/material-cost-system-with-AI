"""Tests for the fail-closed test database isolation (see isolation_guard.py)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from isolation_guard import UnsafeTestDatabase, assert_safe_test_target

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///:memory:",
        "sqlite://",
        "postgresql+psycopg://u:p@127.0.0.1:55432/vspl_mm_test",
    ],
)
def test_allowed_targets_pass(url):
    assert_safe_test_target(url)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://u:p@aws-0-ap-southeast-2.pooler.supabase.com:5432/postgres",
        "postgresql+psycopg://u:p@db.fake-supabase.invalid:5432/postgres",
        "postgresql+psycopg://u:p@localhost:5432/vspl_material_management",  # the application default
        "postgresql+psycopg://u:p@127.0.0.1:5434/vspl_mm_uat_sandbox",
        "postgresql+psycopg://u:p@127.0.0.1:5439/vspl_material_management",
        "postgresql+psycopg://u:p@127.0.0.1:55432/postgres",
        "postgresql+psycopg://u:p@localhost:55432/vspl_mm_test",
        "postgresql+psycopg://u:p@10.0.0.5:55432/vspl_mm_test",
        "sqlite:///some_file.db",
        "mysql+pymysql://u:p@127.0.0.1:3306/x",
    ],
)
def test_unsafe_targets_are_refused_without_leaking_credentials(url):
    with pytest.raises(UnsafeTestDatabase) as exc:
        assert_safe_test_target(url)
    assert ":p@" not in str(exc.value)
    assert "u:p" not in str(exc.value)


def test_application_engine_is_isolated_in_every_run():
    """The module-level engine created at import time must be a permitted target."""
    from app.db.session import SessionLocal

    assert_safe_test_target(SessionLocal.kw["bind"].url)


def test_settings_url_is_a_permitted_target():
    from app.core.config import settings

    assert_safe_test_target(settings.sync_database_url)


def test_remote_environment_variable_cannot_leak_into_a_test_run():
    """A remote DATABASE_URL exported in the shell must be overridden before the app is imported."""
    env = dict(os.environ)
    env["DATABASE_URL"] = "postgresql+psycopg://u:p@db.fake-supabase.invalid:5432/postgres"
    env.pop("TEST_POSTGRES_URL", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q",
         "tests/test_isolation_guard.py::test_application_engine_is_isolated_in_every_run"],
        cwd=BACKEND_DIR, env=env, capture_output=True, text=True, timeout=180,
    )
    assert result.returncode == 0, result.stdout[-800:] + result.stderr[-400:]
    assert "1 passed" in result.stdout
