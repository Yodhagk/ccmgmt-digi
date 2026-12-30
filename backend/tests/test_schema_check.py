import pytest
from sqlalchemy import create_engine, text

from app.core.migrations import SCRIPTS, require_current_schema


def database(tmp_path, revision=None):
    engine = create_engine(f"sqlite:///{(tmp_path / 'schema.db').as_posix()}")
    if revision:
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"))
            connection.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": revision})
    return engine


@pytest.mark.parametrize("revision", [None, SCRIPTS.get_revision(SCRIPTS.get_current_head()).down_revision])
def test_refuses_a_database_behind_the_code(tmp_path, revision):
    with pytest.raises(RuntimeError, match="alembic upgrade head"):
        require_current_schema(database(tmp_path, revision))


@pytest.mark.parametrize("revision", [SCRIPTS.get_current_head(), "from_a_newer_release"])
def test_accepts_a_current_or_newer_database(tmp_path, revision):
    require_current_schema(database(tmp_path, revision))
