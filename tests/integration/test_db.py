# tests/integration/test_db.py
"""Integration tests for database functionality"""
import pytest
from sqlalchemy import create_engine, text
from db.connection import get_engine, init_db
from db.models import Base


@pytest.mark.integration
def test_database_connection():
    """Test that database connection works"""
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1"))
        assert result.scalar() == 1


@pytest.mark.integration
def test_create_tables():
    """Test that tables are created correctly"""
    engine = get_engine()
    init_db(engine)
    import sqlalchemy
    inspector = sqlalchemy.inspect(engine)

    # Check tables exist
    tables = inspector.get_table_names()
    assert "videos" in tables
    assert "transcripts" in tables
    assert "video_embeddings" in tables
