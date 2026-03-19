# agents/product_agent/product_api.py
"""Product API client for fetching product catalog data"""
import httpx
from typing import List, Dict, Optional
from agents.product_agent.mock_data import get_mock_products


class ProductAPIClient:
    """Client for product catalog APIs"""

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=300.0)
        self.use_mock = False

    async def close(self):
        await self.client.aclose()

    async def search_products(
        self,
        category: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        features: Optional[List[str]] = None
    ) -> List[Dict]:
        """Search products from catalog"""
        if self.use_mock:
            return get_mock_products(category, min_price, max_price, features)

        try:
            # Try Fake Store API (free, no auth)
            url = "https://fakestoreapi.com/products"
            response = await self.client.get(url)
            response.raise_for_status()

            products = response.json()

            # Filter and normalize results
            normalized = []
            for product in products:
                norm_product = {
                    "product_id": str(product["id"]),
                    "name": product["title"],
                    "category": product["category"],
                    "price": product["price"],
                    "rating": product["rating"]["rate"],
                    "features": [],  # Fake Store API doesn't provide features
                    "availability": "in_stock",
                    "source": "fakestoreapi"
                }

                # Apply filters
                if category and norm_product["category"] != category:
                    continue
                if min_price and norm_product["price"] < min_price:
                    continue
                if max_price and norm_product["price"] > max_price:
                    continue
                if features:
                    haystack = f"{norm_product['name']} {norm_product['category']}".lower()
                    if not any(feature.lower() in haystack for feature in features):
                        continue

                normalized.append(norm_product)

            return normalized

        except Exception as e:
            # Fallback to mock data on failure
            return get_mock_products(category, min_price, max_price, features)

    async def get_product_details(self, product_id: str) -> Optional[Dict]:
        """Get detailed information for a specific product"""
        if product_id.startswith("mock_"):
            products = get_mock_products()
            for p in products:
                if p["product_id"] == product_id:
                    return p
            return None

        try:
            url = f"https://fakestoreapi.com/products/{product_id}"
            response = await self.client.get(url)
            response.raise_for_status()

            product = response.json()
            return {
                "product_id": str(product["id"]),
                "name": product["title"],
                "category": product["category"],
                "price": product["price"],
                "rating": product["rating"]["rate"],
                "features": [],
                "availability": "in_stock",
                "source": "fakestoreapi"
            }
        except Exception:
            return None
