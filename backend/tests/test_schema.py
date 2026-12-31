"""The models, the migrations and the data dictionary must describe the same tables."""

import re
from pathlib import Path

from alembic import command
from sqlalchemy import text

DICTIONARY = Path(__file__).parents[2] / "docs" / "data-model" / "data-dictionary.md"


def test_models_match_migrations(database):
    command.check(database[1])


def test_data_dictionary_lists_every_column(engine):
    documented = set()
    for section in re.split(r"^### `", DICTIONARY.read_text(), flags=re.M)[1:]:
        table = section.split("`")[0]
        for name, required in re.findall(r"^\| `(\w+)` \| [^|]+\|[^|]*\| (Yes)? *\|", section, flags=re.M):
            documented.add((table, name, bool(required)))
    with engine.connect() as connection:
        actual = connection.execute(
            text(
                "SELECT n.nspname || '.' || c.relname, a.attname, a.attnotnull"
                " FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid"
                " JOIN pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname IN ('platform', 'ingest', 'core') AND c.relkind = 'r'"
                " AND a.attnum > 0 AND NOT a.attisdropped"
            )
        ).all()
        assert documented == {tuple(row) for row in actual}
