# agents/product_agent/mock_data.py
"""Mock product data for fallback scenarios"""

MOCK_PRODUCTS = [
    {
        "product_id": "mock_001",
        "name": "Sony WH-1000XM5",
        "category": "electronics",
        "price": 399.99,
        "rating": 4.8,
        "features": ["wireless", "noise-cancelling", "30hr battery", "multipoint"],
        "availability": "in_stock",
        "source": "mock"
    },
    {
        "product_id": "mock_002",
        "name": "Bose QuietComfort 45",
        "category": "electronics",
        "price": 329.00,
        "rating": 4.6,
        "features": ["wireless", "noise-cancelling", "24hr battery", "comfortable"],
        "availability": "in_stock",
        "source": "mock"
    },
    {
        "product_id": "mock_003",
        "name": "Apple AirPods Max",
        "category": "electronics",
        "price": 549.00,
        "rating": 4.7,
        "features": ["wireless", "noise-cancelling", "20hr battery", "premium build"],
        "availability": "in_stock",
        "source": "mock"
    },
    {
        "product_id": "mock_004",
        "name": "JBL Live 660NC",
        "category": "electronics",
        "price": 199.99,
        "rating": 4.4,
        "features": ["wireless", "noise-cancelling", "44hr battery", "lightweight"],
        "availability": "in_stock",
        "source": "mock"
    },
    {
        "product_id": "mock_005",
        "name": "Sennheiser Momentum 4",
        "category": "electronics",
        "price": 279.99,
        "rating": 4.5,
        "features": ["wireless", "noise-cancelling", "60hr battery", "hi-res audio"],
        "availability": "in_stock",
        "source": "mock"
    }
]


def get_mock_products(category=None, min_price=None, max_price=None, features=None):
    """Get mock products with optional filters"""
    products = MOCK_PRODUCTS

    if category:
        products = [p for p in products if p["category"] == category]

    if min_price is not None:
        products = [p for p in products if p["price"] >= min_price]

    if max_price is not None:
        products = [p for p in products if p["price"] <= max_price]

    if features:
        for feature in features:
            products = [p for p in products if feature.lower() in [f.lower() for f in p["features"]]]

    return products
