# agents/youtube_agent/product_extractor.py
"""Product information extractor from video transcripts"""
from typing import Dict, List, Any, Optional
from pydantic import BaseModel, Field
from core.llm_factory import get_chat_model


class ProductInfo(BaseModel):
    """Structured product information"""
    name: str = Field(description="Product name")
    category: str = Field(description="Product category (e.g., electronics, clothing, food)")
    features: List[str] = Field(description="List of key features")
    price: Optional[float] = Field(default=None, description="Product price in USD if mentioned")
    brand: Optional[str] = Field(default=None, description="Product brand if mentioned")


class ProductExtractor:
    """Extract structured product information from video transcripts"""

    def __init__(self):
        self.llm = get_chat_model()

    def extract(self, transcript: str) -> Dict[str, Any]:
        """Extract product information from transcript"""
        prompt = f"""Extract product information from the following video transcript.
Return ONLY valid JSON output, no additional text.

Transcript:
{transcript}

Extract:
- Product name
- Product category (one of: electronics, clothing, food, beauty, home, sports, automotive, other)
- Key features (list of 3-5 main features)
- Price (if mentioned in USD)
- Brand (if mentioned)

Return valid JSON in this format:
{{
  "name": "string",
  "category": "string",
  "features": ["feature1", "feature2"],
  "price": number or null,
  "brand": "string or null"
}}"""

        try:
            # Try using structured output if supported
            if hasattr(self.llm, 'with_structured_output'):
                structured_llm = self.llm.with_structured_output(ProductInfo)
                result = structured_llm.invoke(prompt)
                return {
                    "name": result.name,
                    "category": result.category,
                    "features": result.features,
                    "price": result.price,
                    "brand": result.brand
                }
            else:
                # Fallback to text parsing
                response = self.llm.invoke(prompt)
                import json
                return json.loads(response.content.strip())
        except Exception as e:
            # Fallback: basic extraction
            return self._basic_extraction(transcript)

    def _basic_extraction(self, transcript: str) -> Dict[str, Any]:
        """Basic extraction using regex patterns"""
        import re

        # Try to extract price
        price_match = re.search(r'\$(\d+(?:\.\d{2})?)', transcript)
        price = float(price_match.group(1)) if price_match else None

        # Try to extract brand
        brands = ["Sony", "Apple", "Samsung", "Nike", "Adidas", "Microsoft", "Google", "Amazon", "Bose"]
        for brand in brands:
            if brand.lower() in transcript.lower():
                return {
                    "name": f"Unknown {brand} Product",
                    "category": "other",
                    "features": [],
                    "price": price,
                    "brand": brand
                }

        return {
            "name": "Unknown",
            "category": "other",
            "features": [],
            "price": price,
            "brand": None
        }
