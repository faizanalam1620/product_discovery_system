# db/connection.py
"""Database connection and session management"""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from core.config import Config
from db.models import Base

_engine = None
_SessionLocal = None


def get_engine():
    """Get database engine"""
    global _engine
    if _engine is None:
        _engine = create_engine(Config.DATABASE_URL, echo=False)
    return _engine


def get_session():
    """Get database session"""
    global _SessionLocal
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _SessionLocal()


def init_db(engine=None):
    """Initialize database tables"""
    if engine is None:
        engine = get_engine()
    Base.metadata.create_all(bind=engine)


def check_pgvector_installed():
    """Check if pgvector extension is installed"""
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'vector'"))
        return result.scalar() is not None


def install_pgvector():
    """Install pgvector extension"""
    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
