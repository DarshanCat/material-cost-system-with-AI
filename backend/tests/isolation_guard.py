"""
Fail-closed database isolation for the test suite.

The only database targets a test run may use are:
  * an in-memory SQLite database, or
  * the disposable PostgreSQL test database 127.0.0.1:55432/vspl_mm_test.

Anything else (any remote host, Supabase, the UAT sandbox on 5434, the local non-production database
on 5439, other local PostgreSQL servers such as the default localhost:5432) is refused. The check
parses the URL and never matches substrings against the whole URL; error messages never contain
credentials.
"""

from __future__ import annotations

from sqlalchemy.engine import URL, make_url

ALLOWED_PG_HOST = "127.0.0.1"
ALLOWED_PG_PORT = 55432
ALLOWED_PG_DATABASE = "vspl_mm_test"


class UnsafeTestDatabase(RuntimeError):
    pass


def _describe(url: URL) -> str:
    return f"{url.get_backend_name()}://{url.host or ''}:{url.port or ''}/{url.database or ''}"


def assert_safe_test_target(raw_url: "str | URL") -> None:
    url = make_url(raw_url) if isinstance(raw_url, str) else raw_url
    backend = url.get_backend_name()

    if backend == "sqlite":
        if url.database in (None, "", ":memory:"):
            return
        raise UnsafeTestDatabase(f"Refusing file-based SQLite test database: {_describe(url)}")

    if backend == "postgresql":
        host = (url.host or "").lower()
        if "supabase" in host:
            raise UnsafeTestDatabase(f"Refusing Supabase host in a test run: {_describe(url)}")
        if (host, url.port, url.database) == (ALLOWED_PG_HOST, ALLOWED_PG_PORT, ALLOWED_PG_DATABASE):
            return
        raise UnsafeTestDatabase(
            f"Refusing PostgreSQL target {_describe(url)}; tests may only use "
            f"{ALLOWED_PG_HOST}:{ALLOWED_PG_PORT}/{ALLOWED_PG_DATABASE}."
        )

    raise UnsafeTestDatabase(f"Refusing unsupported database backend: {_describe(url)}")
