from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import get_settings

settings = get_settings()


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

    engine = create_engine(
        _application_database_url(),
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
        return False

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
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
