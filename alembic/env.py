import os
import sys
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Resolve the backend package relative to this file instead of relying on the
# old, machine-specific Google Colab path.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = REPOSITORY_ROOT / "backend"
sys.path.insert(0, str(BACKEND_PATH))

from app.core.database import Base  # noqa: E402
from app.models import (  # noqa: E402,F401
    Institution,
    User,
    StudentProfile,
    LearningProgress,
)


config = context.config

database_url = os.environ.get("DATABASE_URL")

if not database_url:
    raise RuntimeError(
        "DATABASE_URL secret not found. This variable is reserved for "
        "approved Alembic migration runs."
    )

# SQLAlchemy's psycopg v3 dialect is explicit to match backend/requirements.txt.
if database_url.startswith("postgres://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgres://"):]
elif database_url.startswith("postgresql://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]

config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%")
)

target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(
        url=database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
