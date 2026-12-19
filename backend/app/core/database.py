import logging
import re

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Redact credentials if a driver includes a connection URL in its error text.
_DATABASE_CREDENTIALS = re.compile(
    r"(?i)(postgres(?:ql)?(?:\\+[^:/@]+)?://)[^@\\s]+@"
)


def _redact_database_error(message: str) -> str:
    return _DATABASE_CREDENTIALS.sub(r"\\1[REDACTED]@", message)


class Base(DeclarativeBase):
    pass


engine = None
SessionLocal = None


def _sanitize_connection_url(value: str) -> str:
    """Remove accidental wrapping whitespace/quotes without changing URL encoding."""
    url = value.strip()

    # Dashboard copy/paste can sometimes include a pair of wrapping quotes.
    # Remove only a matching outer pair; never URL-decode credentials here.
    if len(url) >= 2 and url[0] == url[-1] and url[0] in {"'", '"'}:
        url = url[1:-1].strip()

    return url


def _application_database_url() -> str:
    """Return only the least-privilege application connection string."""
    if not settings.SAGE_APP_DATABASE_URL:
        raise RuntimeError(
            "SAGE_APP_DATABASE_URL has not been configured. "
            "The migration DATABASE_URL must not be used by the application."
        )

    url = _sanitize_connection_url(settings.SAGE_APP_DATABASE_URL)

    # psycopg v3 is installed by backend/requirements.txt.
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def initialize_database():
    """Initialise the app-role connection pool; does not modify the schema."""
    global engine, SessionLocal

    if engine is not None:
        return engine

    # Supabase transaction poolers can route successive transactions to
    # different PostgreSQL connections. Psycopg's automatic prepared
    # statements are connection-local, so reusing their names through a
    # transaction pooler can produce DuplicatePreparedStatement and
    # InvalidSqlStatementName errors. Disable automatic preparation by
    # default; an explicit URL query parameter can opt back in when using a
    # session/direct connection.
    database_url = make_url(_application_database_url())
    query = dict(database_url.query)
    connect_args = {"prepare_threshold": None}
    prepare_threshold = query.pop("prepare_threshold", None)
    if prepare_threshold is not None:
        try:
            connect_args["prepare_threshold"] = int(prepare_threshold)
        except (TypeError, ValueError) as exc:
            raise ValueError("prepare_threshold must be an integer.") from exc
        database_url = database_url.set(query=query)

    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=300,
    )
    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    return engine


def check_database_connection() -> bool:
    """Check connectivity without exposing connection details to API clients."""
    if engine is None:
        logger.error("Database connectivity check skipped: engine is not initialized.")
        return False

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        # Log a useful driver error for Vercel Runtime Logs while keeping
        # connection credentials out of the log output and API response.
        safe_error = _redact_database_error(str(exc))
        logger.error(
            "Database connectivity check failed (%s): %s",
            type(exc).__name__,
            safe_error,
        )
        return False


def close_database():
    global engine, SessionLocal

    if engine is not None:
        engine.dispose()

    engine = None
    SessionLocal = None


def get_db():
    if SessionLocal is None:
        raise RuntimeError("Application database has not been initialized.")

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
