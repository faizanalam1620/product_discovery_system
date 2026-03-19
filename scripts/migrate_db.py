# Simple Python-based migration system
# Replaces Alembic with direct Python scripts

import psycopg2
import os
import sys
from datetime import datetime

# Add project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from core.config import Config

def create_tables():
    """Create all database tables from scratch"""
    DATABASE_URL = Config.DATABASE_URL

    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    conn.autocommit = True
    cursor = conn.cursor()

    try:
        # Drop existing tables first (clean slate)
        print("Dropping existing tables...")
        cursor.execute("DROP TABLE IF EXISTS video_embeddings CASCADE;")
        cursor.execute("DROP TABLE IF EXISTS transcripts CASCADE;")
        cursor.execute("DROP TABLE IF EXISTS videos CASCADE;")
        cursor.execute("DROP TABLE IF EXISTS alembic_version CASCADE;")
        conn.commit()
        print("✓ Old tables dropped")

        # Create tables
        print("\nCreating database tables...")

        # Videos table
        cursor.execute("""
            CREATE TABLE videos (
                id SERIAL PRIMARY KEY,
                video_id VARCHAR(50) UNIQUE NOT NULL,
                title TEXT,
                channel_name VARCHAR(255),
                url TEXT NOT NULL,
                processed_at TIMESTAMP,
                last_crawled TIMESTAMP
            );
        """)
        print("✅ Videos table created")

        # Transcripts table
        cursor.execute("""
            CREATE TABLE transcripts (
                id SERIAL PRIMARY KEY,
                video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
                content TEXT NOT NULL,
                language VARCHAR(10) DEFAULT 'en',
                created_at TIMESTAMP
            );
        """)
        print("✓ Transcripts table created")

        # Video Embeddings table (with pgvector)
        cursor.execute("""
            CREATE EXTENSION IF NOT EXISTS vector;
        """)

        cursor.execute("""
            CREATE TABLE video_embeddings (
                id SERIAL PRIMARY KEY,
                video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
                chunk_index INTEGER,
                chunk_text TEXT NOT NULL,
                embedding vector(768),  -- 768 dimensions for nomic-embed-text
                created_at TIMESTAMP
            );
        """)
        print("✓ Video embeddings table created")

        # Alembic version table (to avoid conflicts)
        cursor.execute("""
            CREATE TABLE alembic_version (
                id SERIAL PRIMARY KEY,
                version_num INTEGER NOT NULL,
                version_name VARCHAR(255) NOT NULL,
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        print("✓ Alembic version table created")

        # Insert initial version
        cursor.execute("""
            INSERT INTO alembic_version (version_num, version_name, applied_at)
            VALUES (1, 'fix_pgvector_dimensions', CURRENT_TIMESTAMP)
            ON CONFLICT DO NOTHING;
        """)
        print("✓ Initial alembic version recorded")

        conn.commit()
        print("✓ All tables created successfully!")

    except Exception as e:
        print(f"❌ Error creating tables: {e}")
        conn.rollback()
        raise

def run_migration():
    """Run the pgvector dimension fix migration"""
    print("Running pgvector dimension fix migration...")

    DATABASE_URL = Config.DATABASE_URL
    conn = psycopg2.connect(DATABASE_URL, connect_timeout=10)
    conn.autocommit = True
    cursor = conn.cursor()

    try:
        # Drop existing pgvector extension (this will also drop dependent tables)
        print("Dropping old pgvector extension...")
        cursor.execute("DROP EXTENSION IF EXISTS vector CASCADE;")
        conn.commit()
        print("✓ Old pgvector dropped")

        # Create pgvector extension
        print("Creating pgvector extension...")
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        conn.commit()
        print("✓ Pgvector extension created")

        # Recreate video_embeddings table with correct dimension (768 for nomic-embed-text)
        print("Recreating video_embeddings table with 768 dimensions...")
        cursor.execute("""
            CREATE TABLE video_embeddings (
                id SERIAL PRIMARY KEY,
                video_id INTEGER REFERENCES videos(id) ON DELETE CASCADE,
                chunk_index INTEGER,
                chunk_text TEXT NOT NULL,
                embedding vector(768),
                created_at TIMESTAMP
            );
        """)
        conn.commit()
        print("✓ Video embeddings table recreated")

        conn.commit()
        print("✓ Pgvector dimension fix completed!")

    except Exception as e:
        print(f"❌ Error running migration: {e}")
        conn.rollback()
        raise

if __name__ == "__main__":
    print("=" * 60)
    print("Creating database and tables...")
    create_tables()
    print("\n" + "=" * 60)
    print("✓ Database setup completed!")
    print("\nTo start services, run:")
    print("  ./scripts/start_all.sh")
