# tests/unit/test_router.py
"""Unit tests for task router"""
import pytest
from orchestrator.router import TaskRouter, Intent


def test_classify_youtube_chat():
    """Test classifying YouTube chat intent"""
    router = TaskRouter()
    result = router.classify("What does this video say about headphones?")
    assert result.intent == Intent.YOUTUBE_CHAT


def test_classify_product_search():
    """Test classifying product search intent"""
    router = TaskRouter()
    result = router.classify("Find me wireless headphones under $300")
    assert result.intent == Intent.PRODUCT_SEARCH


def test_classify_combined():
    """Test classifying combined intent"""
    router = TaskRouter()
    result = router.classify("Show me similar products to what's in this video")
    assert result.intent == Intent.COMBINED


def test_classify_with_youtube_url():
    """Test classifying with YouTube URL in context"""
    router = TaskRouter()
    result = router.classify(
        "What does this review say?",
        context={"youtube_url": "https://youtube.com/watch?v=test"}
    )
    assert result.intent == Intent.YOUTUBE_CHAT


def test_classify_with_youtube_url_for_similar_products():
    """YouTube URL + similar-product ask should trigger combined flow"""
    router = TaskRouter()
    result = router.classify(
        "show me similar products like this",
        context={"youtube_url": "https://youtube.com/watch?v=test"}
    )
    assert result.intent == Intent.COMBINED


def test_classify_with_youtube_url_for_same_described_product():
    """YouTube URL + 'same described product' phrasing should trigger combined flow"""
    router = TaskRouter()
    result = router.classify(
        "if same described product show me",
        context={"youtube_url": "https://youtube.com/watch?v=test"}
    )
    assert result.intent == Intent.COMBINED


def test_needs_youtube_agent():
    """Test checking if YouTube Agent is needed"""
    router = TaskRouter()
    assert router.needs_youtube_agent(Intent.YOUTUBE_CHAT)
    assert router.needs_youtube_agent(Intent.COMBINED)
    assert not router.needs_youtube_agent(Intent.PRODUCT_SEARCH)


def test_needs_product_agent():
    """Test checking if Product Agent is needed"""
    router = TaskRouter()
    assert router.needs_product_agent(Intent.PRODUCT_SEARCH)
    assert router.needs_product_agent(Intent.COMBINED)
    assert not router.needs_product_agent(Intent.YOUTUBE_CHAT)
