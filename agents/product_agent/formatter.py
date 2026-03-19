# agents/product_agent/formatter.py
"""Response formatter for product agent"""
from typing import List, Dict, Any
from pydantic import BaseModel


class ProductDetails(BaseModel):
    """Structured product details"""
    product_id: str
    name: str
    category: str
    price: float
    rating: float
    features: List[str]
    availability: str
    source: str


class SearchResponse(BaseModel):
    """Search products response"""
    products: List[ProductDetails]
    total: int
    source: str = "api"


class ResponseFormatter:
    """Format product API responses"""

    @staticmethod
    def format_product(product: Dict[str, Any]) -> Dict[str, Any]:
        """Format a single product"""
        return {
            "product_id": product.get("product_id", ""),
            "name": product.get("name", ""),
            "category": product.get("category", ""),
            "price": product.get("price", 0.0),
            "rating": product.get("rating", 0.0),
            "features": product.get("features", []),
            "availability": product.get("availability", "unknown"),
            "source": product.get("source", "unknown")
        }

    @staticmethod
    def format_search_results(products: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Format search results"""
        formatted = [ResponseFormatter.format_product(p) for p in products]
        return {
            "products": formatted,
            "total": len(formatted),
            "source": formatted[0]["source"] if formatted else "none"
        }
