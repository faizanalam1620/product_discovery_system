# orchestrator/router.py
"""Task router for intent classification"""
import json
import logging
from enum import Enum
from typing import Optional
from dataclasses import dataclass
from pydantic import BaseModel, Field
from core.llm_factory import get_chat_model

logger = logging.getLogger(__name__)


class Intent(Enum):
    """User intent classification"""
    YOUTUBE_CHAT = "youtube_chat"
    PRODUCT_SEARCH = "product_search"
    COMBINED = "combined"


@dataclass
class RoutingResult:
    """Result from intent classification"""
    intent: Intent
    youtube_url: Optional[str] = None
    confidence: float = 0.0


class RouterDecision(BaseModel):
    """Structured output schema for intent router"""
    intent: str = Field(description="One of: youtube_chat, product_search, combined")
    confidence: float = Field(default=0.7, ge=0.0, le=1.0)
    reason: Optional[str] = Field(default=None)


class TaskRouter:
    """Route user requests to appropriate agents based on intent"""

    def __init__(self):
        self.llm = get_chat_model()
        self.structured_router = None
        if hasattr(self.llm, "with_structured_output"):
            try:
                self.structured_router = self.llm.with_structured_output(RouterDecision)
            except Exception:
                self.structured_router = None

        self.system_prompt = """You are the intent router for a federated multi-agent product-discovery system.

Classify each user query into exactly one intent:
- youtube_chat: user wants analysis, summary, facts, sentiment, features, pricing, or Q&A from a YouTube video's transcript/context.
- product_search: user wants catalog search/recommendations without relying on a YouTube video context.
- combined: user explicitly asks for similar/alternative/recommended products based on a specific YouTube video context.

Routing rules (strict):
1) If youtube_url is provided:
   - Use combined ONLY when user asks for similar/alternative/recommended products from that video.
   - Otherwise use youtube_chat.
2) If youtube_url is missing:
   - If query is video-context dependent (e.g. "in this video", "like this", "from review"), choose youtube_chat (system will ask for URL).
   - If query is generic catalog search, choose product_search.
3) Never choose combined when youtube_url is missing.
4) Be conservative: if uncertain between youtube_chat and combined, pick youtube_chat.

Return ONLY valid JSON with keys: intent, confidence, reason.
"""

    @staticmethod
    def _map_intent(intent_value: str) -> Intent:
        intent_map = {
            "youtube_chat": Intent.YOUTUBE_CHAT,
            "product_search": Intent.PRODUCT_SEARCH,
            "combined": Intent.COMBINED,
        }
        return intent_map.get(intent_value, Intent.PRODUCT_SEARCH)

    def _classify_with_model(self, user_query: str, youtube_url: Optional[str]) -> Optional[RoutingResult]:
        """Classify intent using model-driven structured output."""
        user_prompt = (
            f"User query: {user_query}\n"
            f"youtube_url_provided: {'yes' if youtube_url else 'no'}\n"
            f"youtube_url: {youtube_url or 'none'}\n"
        )

        try:
            if self.structured_router is not None:
                result = self.structured_router.invoke(
                    [
                        {"role": "system", "content": self.system_prompt},
                        {"role": "user", "content": user_prompt},
                    ]
                )
                intent = self._map_intent(result.intent)
                return RoutingResult(
                    intent=intent,
                    youtube_url=youtube_url,
                    confidence=float(result.confidence),
                )

            # Fallback for models without structured output support.
            raw = self.llm.invoke(
                [
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt},
                ]
            )
            content = getattr(raw, "content", str(raw))
            parsed = json.loads(content.strip())
            intent = self._map_intent(str(parsed.get("intent", "product_search")))
            confidence = float(parsed.get("confidence", 0.6))
            return RoutingResult(intent=intent, youtube_url=youtube_url, confidence=confidence)
        except Exception as e:
            logger.warning("Model-driven routing failed, using heuristic fallback: %s", str(e))
            return None

    def _classify_with_heuristics(self, user_query: str, context: Optional[dict] = None) -> RoutingResult:
        """Heuristic fallback classifier for reliability."""
        context = context or {}
        query_lower = user_query.lower()

        youtube_keywords = ["what does", "video say", "about", "explain", "describe", "summarize", "video", "review", "tell me", "show me"]
        product_keywords = ["find", "search", "similar", "recommend", "products", "buy", "price", "under", "over", "between"]
        combined_keywords = ["similar products", "find like", "recommend from video", "alternatives", "like this"]

        youtube_url = context.get("youtube_url")
        if youtube_url:
            for kw in combined_keywords:
                if kw in query_lower:
                    return RoutingResult(intent=Intent.COMBINED, youtube_url=youtube_url, confidence=0.92)

            combined_actions = [
                "similar",
                "alternative",
                "alternatives",
                "recommend",
                "recommendation",
                "find like",
                "compare",
                "comparison",
                "same",
                "show me same",
            ]
            combined_targets = ["product", "products", "option", "options", "phone", "phones", "item", "items", "catalog"]
            combined_phrases = [
                "same described product",
                "show me same product",
                "show me similar products",
                "products like this",
            ]
            has_combined_phrase = any(p in query_lower for p in combined_phrases)
            has_action_target_combo = any(a in query_lower for a in combined_actions) and any(
                t in query_lower for t in combined_targets
            )
            if has_combined_phrase or has_action_target_combo:
                return RoutingResult(intent=Intent.COMBINED, youtube_url=youtube_url, confidence=0.85)

            return RoutingResult(intent=Intent.YOUTUBE_CHAT, youtube_url=youtube_url, confidence=0.8)

        for kw in combined_keywords:
            if kw in query_lower:
                return RoutingResult(intent=Intent.COMBINED, confidence=0.72)

        # No YouTube URL: if query depends on video context, route as youtube_chat to prompt for URL.
        video_context_markers = ["this video", "from this video", "from this review", "like this", "that video", "the review"]
        if any(marker in query_lower for marker in video_context_markers):
            return RoutingResult(intent=Intent.YOUTUBE_CHAT, confidence=0.7)

        has_youtube = any(kw in query_lower for kw in youtube_keywords)
        has_product = any(kw in query_lower for kw in product_keywords)

        if has_youtube:
            return RoutingResult(intent=Intent.YOUTUBE_CHAT, confidence=0.7)
        if has_product:
            return RoutingResult(intent=Intent.PRODUCT_SEARCH, confidence=0.8)
        return RoutingResult(intent=Intent.PRODUCT_SEARCH, confidence=0.5)

    def classify(self, user_query: str, context: Optional[dict] = None) -> RoutingResult:
        """Classify user intent with model-first routing + heuristic fallback."""
        context = context or {}
        youtube_url = context.get("youtube_url")

        model_result = self._classify_with_model(user_query, youtube_url)
        if model_result:
            return model_result

        return self._classify_with_heuristics(user_query, context)

    def needs_youtube_agent(self, intent: Intent) -> bool:
        """Check if request needs YouTube Agent"""
        return intent in [Intent.YOUTUBE_CHAT, Intent.COMBINED]

    def needs_product_agent(self, intent: Intent) -> bool:
        """Check if request needs Product Agent"""
        return intent in [Intent.PRODUCT_SEARCH, Intent.COMBINED]
