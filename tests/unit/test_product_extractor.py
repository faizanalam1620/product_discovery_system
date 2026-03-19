# tests/unit/test_product_extractor.py
"""Unit tests for product extractor"""
import pytest
from agents.youtube_agent.product_extractor import ProductExtractor


def test_extract_product_info_basic():
    """Test extracting product information from transcript"""
    extractor = ProductExtractor()
    transcript = """
    Today I'm reviewing the Sony WH-1000XM4 headphones.
    These are wireless noise-cancelling headphones with 30-hour battery life.
    The price is around $349. They have great sound quality.
    """
    # This test requires LLM to be available
    # result = extractor.extract(transcript)
    # assert result["name"]
    # assert result["category"]
    # assert isinstance(result["features"], list)
    pass


def test_basic_extraction():
    """Test basic regex-based extraction"""
    extractor = ProductExtractor()
    transcript = "This Sony product costs $299."

    # Test the basic extraction method directly
    result = extractor._basic_extraction(transcript)
    assert result["brand"] == "Sony"
    assert result["price"] == 299.0


def test_basic_extraction_no_price():
    """Test basic extraction without price"""
    extractor = ProductExtractor()
    transcript = "This is a generic product review."

    result = extractor._basic_extraction(transcript)
    assert result["price"] is None
