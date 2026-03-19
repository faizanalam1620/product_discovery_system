"""Fix pgvector dimension configuration

Revision ID: fix_pgvector_dimensions
Revises: fix_pgvector_dimensions
Create Date: 2026-03-19
Down Revision: None

"""
from alembic import op
import sqlalchemy as sa

# Revision identifiers, used by Alembic.
revision = 'fix_pgvector_dimensions'
down_revision = None
branch_labels = ('fix_pgvector_dimensions',)
depends_on = None


def upgrade():
    """Fix pgvector dimension configuration"""
    # Recreate pgvector extension with correct dimension (768)
    op.execute("""
        -- Drop existing pgvector extension
        DROP EXTENSION IF EXISTS vector CASCADE;

        -- Create pgvector extension with correct dimension (768 for nomic-embed-text)
        CREATE EXTENSION IF NOT EXISTS vector;

        -- Set dimension to 768 (nomic-embed-text produces 768 dimensions)
        ALTER EXTENSION vector SET
            dimensions = 768;
    """)


def downgrade():
    """Revert pgvector dimension configuration"""
    # Drop pgvector extension
    op.execute("""
        DROP EXTENSION IF EXISTS vector CASCADE;
    """)
