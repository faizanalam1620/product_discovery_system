# orchestrator/response_aggregator.py
"""Response aggregator for multi-agent responses"""
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ResponseAggregator:
    """Aggregate responses from multiple agents"""

    @staticmethod
    def _normalize_response(response: Optional[Dict[str, Any]], response_type: str) -> Optional[Dict[str, Any]]:
        """Normalize and validate response type"""
        if response and isinstance(response, dict):
            return response
        elif response:
            logger.warning(f"Invalid {response_type} type: {type(response)}")
        return None

    @staticmethod
    def _format_youtube_response(youtube_response: Dict[str, Any]) -> str:
        """Format YouTube response with video title and sources"""
        answer = youtube_response.get("answer", "No response from YouTube Agent")
        video_title = youtube_response.get("title", "Unknown Video")
        sources = youtube_response.get("sources", [])

        # Format with video title
        if video_title and video_title != "Unknown Video":
            response = f"Based on the video \"{video_title}\":\n\n{answer}"
        else:
            response = answer

        # Add sources if available
        if sources:
            response += "\n\n**Sources:**\n"
            for i, source in enumerate(sources[:3], 1):
                response += f"{i}. {source}\n"

        return response

    @staticmethod
    def aggregate(
        youtube_response: Optional[Dict[str, Any]] = None,
        product_response: Optional[Dict[str, Any]] = None,
        intent: str = "youtube_chat"
    ) -> Dict[str, Any]:
        """Aggregate responses into unified format"""
        logger.info(f"Aggregating responses: intent={intent}")

        result = {"intent": intent}
        result["youtube_data"] = ResponseAggregator._normalize_response(youtube_response, "youtube_response")
        result["product_data"] = ResponseAggregator._normalize_response(product_response, "product_response")

        # Intent-specific formatting
        intent_handlers = {
            "combined": lambda: ResponseAggregator._format_combined(result["youtube_data"], result["product_data"]),
            "youtube_chat": lambda: ResponseAggregator._format_youtube_response(result["youtube_data"]) if result["youtube_data"] else "Please provide a YouTube URL to analyze the video content.",
            "product_search": lambda: f"Found {len(product_response.get('products', []) if product_response else [])} products matching your search."
        }

        result["final_response"] = intent_handlers.get(intent, lambda: "I'm sorry, but I'm not sure how to help with that request.")()

        logger.info(f"Aggregated result: {result}")
        return result

    @staticmethod
    def _format_combined(
        youtube_data: Optional[Dict[str, Any]],
        product_data: Optional[Dict[str, Any]]
    ) -> str:
        """Format combined response"""
        if youtube_data and youtube_data.get("error"):
            return youtube_data.get("answer", "Unable to process the YouTube video.")

        parts = []

        has_catalog_products = bool(product_data and product_data.get("products"))

        if youtube_data:
            product = youtube_data.get("product")
            if product:
                name = product.get("name")
                category = product.get("category")
                features = product.get("features") or []
                price = product.get("price")
                has_meaningful_product = bool(
                    (name and name.lower() not in {"unknown", "product from video"})
                    or (category and category.lower() not in {"unknown", "other"})
                    or features
                    or price is not None
                )

                if has_meaningful_product:
                    parts.append("Structured product details from video:")
                    parts.append(f"- name: {name}")
                    parts.append(f"- category: {category}")
                    parts.append(f"- features: {', '.join(features) if features else 'N/A'}")
                    parts.append(f"- price: {price if price is not None else 'N/A'}")
                    parts.append("")
            elif not has_catalog_products:
                answer = youtube_data.get("answer")
                if answer:
                    parts.append(answer)
                    parts.append("")
                    parts.append("No close matches were found in the current product catalog for this video context.")

        if has_catalog_products:
            parts.append("**Similar products found:**")
            for p in product_data["products"][:5]:
                parts.append(f"- {p['name']} - ${p['price']} ({p['source']})")
        elif youtube_data and youtube_data.get("product"):
            parts.append("No similar products were found in the current product catalog for this price range/context.")

        return "\n".join(parts) if parts else "No results found."
