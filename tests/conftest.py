"""Shared fixtures: a seeded temporary database and its schema."""
import pytest

from app.agent.schema import schema_snapshot, table_columns
from data.seed import create_database


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("text2sql") / "store.db"
    create_database(path)
    return path


@pytest.fixture(scope="session")
def tables(db_path):
    return table_columns(schema_snapshot(str(db_path)))
