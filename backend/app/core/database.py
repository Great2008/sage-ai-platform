
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import get_settings

settings = get_settings()


class Base(DeclarativeBase):
    pass


engine = None
SessionLocal = None


def initialize_database():
    global engine, SessionLocal

    if not settings.DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL has not been configured."
        )

    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True
    )

    SessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False
    )

    return engine


def get_db():
    if SessionLocal is None:
        raise RuntimeError(
            "Database has not been initialized."
        )

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
