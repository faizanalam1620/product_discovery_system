# agents/youtube_agent/rag_pipeline.py
"""RAG pipeline for querying video content"""
import json
import logging
from typing import Any, List, Optional

from langchain.text_splitter import RecursiveCharacterTextSplitter
from core.llm_factory import get_chat_model
from core.config import Config
from db.connection import get_session
from db.models import Transcript, VideoEmbedding

logger = logging.getLogger(__name__)


class RAGPipeline:
    """RAG pipeline for querying video content"""

    def __init__(self, video_id: int):
        self.video_id = video_id
        self.llm = get_chat_model()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP,
        )

    @staticmethod
    def _coerce_vector(value: Any) -> Optional[List[float]]:
        """Normalize vector payloads coming from pgvector/SQLAlchemy."""
        if value is None:
            return None

        if isinstance(value, list):
            return [float(v) for v in value]

        if isinstance(value, tuple):
            return [float(v) for v in value]

        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return [float(v) for v in parsed]
            except json.JSONDecodeError:
                raw_values = value.strip("[]").split(",")
                cleaned = [v.strip() for v in raw_values if v.strip()]
                if cleaned:
                    return [float(v) for v in cleaned]
            return None

        if hasattr(value, "tolist"):
            as_list = value.tolist()
            if isinstance(as_list, list):
                return [float(v) for v in as_list]

        return None

    def _transcript_fallback(self, session, top_k: int) -> List[dict]:
        """Fallback context when vector similarity cannot be computed."""
        transcript = (
            session.query(Transcript)
            .filter(Transcript.video_id == self.video_id)
            .first()
        )
        if not transcript or not transcript.content:
            return []

        chunks = self.text_splitter.split_text(transcript.content)
        return [
            {"text": chunk, "score": 0.0, "chunk_index": idx}
            for idx, chunk in enumerate(chunks[:top_k])
        ]

    def retrieve(self, query: str, top_k: int = 5) -> List[dict]:
        """Retrieve relevant chunks using text similarity search"""
        session = get_session()
        try:
            # Get embeddings for this video
            embeddings = session.query(VideoEmbedding).filter(
                VideoEmbedding.video_id == self.video_id
            ).order_by(VideoEmbedding.chunk_index).all()
            logger.info("Retrieved %d embedding chunks for video_id=%s", len(embeddings), self.video_id)

            if not embeddings:
                return self._transcript_fallback(session, top_k)

            # Calculate similarity for each embedding using Python
            from core.llm_factory import get_embeddings
            embedding_fn = get_embeddings()
            query_embedding = self._coerce_vector(embedding_fn.embed_query(query))
            if not query_embedding:
                return self._transcript_fallback(session, top_k)

            results = []
            chunk_fallback = []
            for emb in embeddings:
                if emb.chunk_text:
                    chunk_fallback.append(
                        {
                            "text": emb.chunk_text,
                            "score": 0.0,
                            "chunk_index": emb.chunk_index,
                        }
                    )

                embedding_vector = self._coerce_vector(emb.embedding)
                if not embedding_vector:
                    continue

                similarity = self._cosine_similarity(query_embedding, embedding_vector)
                results.append({
                    "text": emb.chunk_text,
                    "score": similarity,
                    "chunk_index": emb.chunk_index
                })

            # Sort by similarity and return top_k
            if results:
                results.sort(key=lambda x: x["score"], reverse=True)
                return results[:top_k]

            if chunk_fallback:
                logger.warning(
                    "Vector similarity unavailable for video_id=%s, using chunk-text fallback.",
                    self.video_id,
                )
                return chunk_fallback[:top_k]

            return self._transcript_fallback(session, top_k)

        finally:
            session.close()

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        import math
        if not vec1 or not vec2:
            return 0.0

        # Keep dimensions aligned if providers differ unexpectedly.
        size = min(len(vec1), len(vec2))
        if size == 0:
            return 0.0

        left = vec1[:size]
        right = vec2[:size]

        dot = sum(a * b for a, b in zip(left, right))
        norm1 = math.sqrt(sum(a * a for a in left))
        norm2 = math.sqrt(sum(b * b for b in right))
        return dot / (norm1 * norm2) if norm1 * norm2 > 0 else 0

    def query(self, question: str, context_chunks: Optional[List[dict]] = None) -> str:
        """Query the video content with a question"""
        if context_chunks is None:
            context_chunks = self.retrieve(question, top_k=3)

        if not context_chunks:
            return "I could not retrieve context for this video."

        # Build context from chunks
        context = "\n\n".join([chunk["text"] for chunk in context_chunks])

        # Generate response using LLM
        prompt = f"""Based on the following video transcript, answer the user's question.

Video Transcript:
{context}

Question: {question}

Answer:"""

        response = self.llm.invoke(prompt)
        return response.content
