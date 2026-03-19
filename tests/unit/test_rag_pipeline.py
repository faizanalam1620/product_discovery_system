# tests/unit/test_rag_pipeline.py
"""Unit tests for RAG pipeline"""
import pytest
from agents.youtube_agent.rag_pipeline import RAGPipeline


def test_create_rag_pipeline():
    """Test creating RAG pipeline"""
    pipeline = RAGPipeline(video_id=1)
    assert pipeline is not None
    assert pipeline.video_id == 1


def test_cosine_similarity():
    """Test cosine similarity calculation"""
    pipeline = RAGPipeline(video_id=1)
    vec1 = [1.0, 0.0, 0.0]
    vec2 = [1.0, 0.0, 0.0]
    vec3 = [0.0, 1.0, 0.0]

    # Same vectors should have similarity of 1
    assert abs(pipeline._cosine_similarity(vec1, vec2) - 1.0) < 0.001

    # Perpendicular vectors should have similarity of 0
    assert abs(pipeline._cosine_similarity(vec1, vec3) - 0.0) < 0.001


def test_retrieve_relevant_chunks():
    """Test retrieving relevant chunks from video"""
    # This test requires embeddings to be in database
    # For now, just test that it returns an empty list when no data
    pipeline = RAGPipeline(video_id=1)
    chunks = pipeline.retrieve("test query")
    assert isinstance(chunks, list)


def test_coerce_vector_from_string():
    """Vector parser should support JSON string vectors."""
    vector = RAGPipeline._coerce_vector("[1.0, 2.5, -3]")
    assert vector == [1.0, 2.5, -3.0]


def test_coerce_vector_from_tolist_object():
    """Vector parser should support ndarray-like objects."""
    class Vec:
        def tolist(self):
            return [0.1, 0.2, 0.3]

    vector = RAGPipeline._coerce_vector(Vec())
    assert vector == [0.1, 0.2, 0.3]
