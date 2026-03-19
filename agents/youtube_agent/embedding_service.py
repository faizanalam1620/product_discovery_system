# agents/youtube_agent/embedding_service.py
"""Embedding service for managing embeddings in pgvector"""
from typing import List, Optional
from sqlalchemy.orm import Session
from langchain.text_splitter import RecursiveCharacterTextSplitter
from core.llm_factory import get_embeddings
from core.config import Config
from db.connection import get_session
from db.models import Video, Transcript, VideoEmbedding

class EmbeddingService:
    """Service for managing embeddings in pgvector"""

    def __init__(self):
        self.embeddings = get_embeddings()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP
        )

    def check_video_exists(self, video_id: str) -> Optional[Video]:
        """Check if video already exists in database"""
        session = get_session()
        try:
            video = session.query(Video).filter(Video.video_id == video_id).first()
            return video
        except Exception:
            return None
        finally:
            session.close()

    def has_embeddings(self, video_db_id: int) -> bool:
        """Check whether a video has at least one stored embedding chunk."""
        session = get_session()
        try:
            return (
                session.query(VideoEmbedding.id)
                .filter(VideoEmbedding.video_id == video_db_id)
                .first()
                is not None
            )
        finally:
            session.close()

    def create_video_record(
        self,
        video_id: str,
        title: Optional[str] = None,
        channel_name: Optional[str] = None,
        url: str = ""
    ) -> Video:
        """Create a new video record"""
        session = get_session()
        try:
            video = Video(
                video_id=video_id,
                title=title,
                channel_name=channel_name,
                url=url
            )
            session.add(video)
            session.commit()
            session.refresh(video)
            return video
        finally:
            session.close()

    def embed_and_store(self, video_id: int, transcript: str) -> List[VideoEmbedding]:
        """Embed transcript chunks and store in database"""
        # Split transcript into chunks
        chunks = self.text_splitter.split_text(transcript)

        session = get_session()
        try:
            existing_transcript = session.query(Transcript).filter(
                Transcript.video_id == video_id
            ).first()
            if existing_transcript:
                existing_transcript.content = transcript
            else:
                session.add(
                    Transcript(
                        video_id=video_id,
                        content=transcript,
                        language="en",
                    )
                )

            embeddings = []
            for i, chunk in enumerate(chunks):
                # Generate embedding as list of floats
                embedding_vector = self.embeddings.embed_query(chunk)
                # Create embedding record with vector type
                embedding = VideoEmbedding(
                    video_id=video_id,
                    chunk_index=i,
                    chunk_text=chunk,
                    embedding=embedding_vector  # Now stores as list[float] for VECTOR type
                )
                session.add(embedding)
                embeddings.append(embedding)

            session.commit()
            return embeddings
        finally:
            session.close()

    def get_embeddings_for_video(self, video_id: int) -> List[VideoEmbedding]:
        """Retrieve all embeddings for a video"""
        session = get_session()
        try:
            return session.query(VideoEmbedding).filter(
                VideoEmbedding.video_id == video_id
            ).order_by(VideoEmbedding.chunk_index).all()
        finally:
            session.close()
