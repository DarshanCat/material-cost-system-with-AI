"""
Append-only protection for `issue_line_allocations` (same layers as app/db/item_code_guard.py):

1. ORM guard on UPDATE/DELETE through the unit of work, and on bulk ORM update()/delete().
2. SQLite triggers (installed on create_all, i.e. the test database).
3. PostgreSQL triggers, executed by Alembic revision 020 (SQL frozen inline there; a test asserts it matches).
"""
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.db.item_code_guard import pg_downgrade_sql, pg_upgrade_sql, sqlite_trigger_ddl  # noqa: F401  (shared SQL)
from app.models.issue_allocation import IssueLineAllocation

TABLE = IssueLineAllocation.__tablename__


class AllocationImmutableError(Exception):
    """Raised when code attempts to modify or delete an issue line allocation."""


def _message() -> str:
    return f"{TABLE} is append-only: UPDATE, DELETE and TRUNCATE are not permitted"


def _reject_mutation(mapper, connection, target):  # noqa: ARG001
    raise AllocationImmutableError(_message())


def _reject_bulk(orm_execute_state):
    if not (orm_execute_state.is_update or orm_execute_state.is_delete):
        return
    for m in orm_execute_state.all_mappers:
        if m.class_ is IssueLineAllocation:
            raise AllocationImmutableError(f"{_message()} (bulk statement).")


def install_allocation_guard() -> None:
    """Register the ORM guard and SQLite triggers (idempotent; called once from app.models)."""
    if getattr(install_allocation_guard, "_done", False):
        return
    event.listen(IssueLineAllocation, "before_update", _reject_mutation)
    event.listen(IssueLineAllocation, "before_delete", _reject_mutation)
    for ddl in sqlite_trigger_ddl(TABLE):
        event.listen(IssueLineAllocation.__table__, "after_create", ddl.execute_if(dialect="sqlite"))
    event.listen(Session, "do_orm_execute", _reject_bulk)
    install_allocation_guard._done = True
