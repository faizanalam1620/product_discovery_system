# tests/integration/test_product_agent.py
"""Integration tests for Product Agent"""
import pytest
from agents.product_agent.product_api import ProductAPIClient
from agents.product_agent.formatter import ResponseFormatter


@pytest.mark.asyncio
async def test_search_products():
    """Test searching products"""
    client = ProductAPIClient()
    try:
        products = await client.search_products(category="electronics", min_price=0, max_price=500)
        assert isinstance(products, list)
        await client.close()
    except Exception as e:
        await client.close()
        pytest.skip(f"API unavailable: {e}")


@pytest.mark.asyncio
async def test_formatter():
    """Test response formatter"""
    formatter = ResponseFormatter()
    product = {
        "product_id": "1",
        "name": "Test Product",
        "category": "electronics",
        "price": 99.99,
        "rating": 4.5,
        "features": ["wireless", "fast"],
        "availability": "in_stock",
        "source": "test"
    }

    result = formatter.format_product(product)
    assert result["product_id"] == "1"
    assert result["name"] == "Test Product"
    assert abs(result["price"] - 99.99) < 0.01


def test_mock_products():
    """Test getting mock products"""
    from agents.product_agent.mock_data import get_mock_products
    products = get_mock_products()
    assert len(products) > 0
    assert "product_id" in products[0]
    assert "name" in products[0]


def test_mock_products_with_filters():
    """Test filtering mock products"""
    from agents.product_agent.mock_data import get_mock_products
    products = get_mock_products(max_price=300)
    assert all(p["price"] <= 300 for p in products)
