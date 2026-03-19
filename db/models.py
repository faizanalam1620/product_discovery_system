# db/models.py
"""Database models for product discovery system"""
from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship, declarative_base
from pgvector.sqlalchemy import Vector

Base = declarative_base()


class Video(Base):
    """YouTube video metadata"""
    __tablename__ = "videos"

    id = Column(Integer, primary_key=True)
    video_id = Column(String(50), unique=True, nullable=False, index=True)
    title = Column(Text)
    channel_name = Column(String(255))
    url = Column(Text, nullable=False)
    processed_at = Column(TIMESTAMP)
    last_crawled = Column(TIMESTAMP)

    # Relationships
    transcripts = relationship("Transcript", back_populates="video", cascade="all, delete-orphan")
    embeddings = relationship("VideoEmbedding", back_populates="video", cascade="all, delete-orphan")


class Transcript(Base):
    """Video transcript content"""
    __tablename__ = "transcripts"

    id = Column(Integer, primary_key=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    content = Column(Text, nullable=False)
    language = Column(String(10), default="en")

    # Relationships
    video = relationship("Video", back_populates="transcripts")


class VideoEmbedding(Base):
    """Vector embeddings for video chunks"""
    __tablename__ = "video_embeddings"

    id = Column(Integer, primary_key=True)
    video_id = Column(Integer, ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(768), nullable=True)
    created_at = Column(TIMESTAMP)

    # Relationships
    video = relationship("Video", back_populates="embeddings")

    __table_args__ = (
        UniqueConstraint('video_id', 'chunk_index', name='uq_video_chunk'),
    )
