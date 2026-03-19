# db/migrations/versions/001_initial_schema.py
"""Initial schema with videos, transcripts, and video_embeddings tables

Revision ID: 001
Revises:
Create Date: 2025-03-18

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Install pgvector extension
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')

    # Create videos table
    op.create_table(
        'videos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.String(length=50), nullable=False),
        sa.Column('title', sa.Text(), nullable=True),
        sa.Column('channel_name', sa.String(length=255), nullable=True),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('processed_at', sa.TIMESTAMP(), nullable=True),
        sa.Column('last_crawled', sa.TIMESTAMP(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('video_id')
    )
    op.create_index(op.f('ix_videos_video_id'), 'videos', ['video_id'], unique=True)

    # Create transcripts table
    op.create_table(
        'transcripts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('language', sa.String(length=10), nullable=True),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )

    # Create video_embeddings table with TEXT embedding column
    op.create_table(
        'video_embeddings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('chunk_text', sa.Text(), nullable=False),
        sa.Column('embedding', sa.Text(), nullable=True),  # Store as TEXT string (will be cast to vector at query time)
        sa.Column('created_at', sa.TIMESTAMP(), nullable=True),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('video_id', 'chunk_index', name='uq_video_chunk')
    )

    # Create index on chunk_index for faster lookups
    op.create_index('ix_video_embeddings_chunk_index', 'video_embeddings', ['video_id', 'chunk_index'])

    # Note: VECTOR extension may not be available in all PostgreSQL versions
    # For production, ensure pgvector is installed and vector type is available


def downgrade() -> None:
    op.drop_index('ix_video_embeddings_chunk_index', table_name='video_embeddings')
    op.drop_table('video_embeddings')
    op.drop_table('transcripts')
    op.drop_index(op.f('index_videos_video_id'), table_name='videos')
    op.drop_table('videos')
