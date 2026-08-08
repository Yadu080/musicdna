"""Minimal additive migrations for SQLite dev databases.

`Base.metadata.create_all` creates missing tables but never alters
existing ones, so a dev database created before a column was added would
break on the next boot. This walks the declared models and ADDs any
column SQLite doesn't have yet. Additive only — it never drops or
retypes anything.

Production (Postgres) should use Alembic; this exists so that pulling new
code never means "delete your local database".
"""

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from database.db import Base

logger = logging.getLogger(__name__)

# SQLite needs a literal default for ADD COLUMN on a non-null column.
_SQLITE_DEFAULTS = {
    "JSON": "'{}'",
    "VARCHAR": "''",
    "TEXT": "''",
    "INTEGER": "0",
    "FLOAT": "0",
    "BOOLEAN": "0",
}


def run(engine: Engine) -> None:
    if not engine.url.get_backend_name().startswith("sqlite"):
        return  # Postgres deployments use Alembic

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue
            have = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in have:
                    continue
                type_sql = column.type.compile(engine.dialect)
                default = _SQLITE_DEFAULTS.get(type_sql.split("(")[0].upper(), "NULL")
                if column.nullable:
                    clause = f"{column.name} {type_sql}"
                else:
                    clause = f"{column.name} {type_sql} NOT NULL DEFAULT {default}"
                conn.execute(text(f"ALTER TABLE {table.name} ADD COLUMN {clause}"))
                logger.info("migrated: added %s.%s", table.name, column.name)
