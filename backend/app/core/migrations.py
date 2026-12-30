"""Refuse to serve a database that has not had this code's migrations applied."""
from __future__ import annotations

from pathlib import Path

from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import Engine

SCRIPTS = ScriptDirectory(str(Path(__file__).resolve().parents[2] / "migrations"))


def require_current_schema(engine: Engine) -> None:
    with engine.connect() as connection:
        applied = set(MigrationContext.configure(connection).get_current_heads())
    known = {script.revision for script in SCRIPTS.walk_revisions()}
    # A revision this code has never heard of means a newer release migrated first; let old code keep running.
    if applied - known or applied == set(SCRIPTS.get_heads()):
        return
    raise RuntimeError(
        f"Database is at {', '.join(sorted(applied)) or 'no revision'}, code expects "
        f"{', '.join(SCRIPTS.get_heads())}. Run: python -m alembic upgrade head"
    )
