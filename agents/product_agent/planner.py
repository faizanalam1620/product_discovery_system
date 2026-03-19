# agents/product_agent/planner.py
"""LLM-assisted search planning for Product Discovery Agent."""
import json
import logging
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from core.llm_factory import get_chat_model

logger = logging.getLogger(__name__)


ALLOWED_CATEGORIES = {
    "electronics",
    "jewelery",
    "women's clothing",
    "men's clothing",
}


class SearchStep(BaseModel):
    """Single catalog search step."""

    category: Optional[str] = Field(default=None)
    min_price: Optional[float] = Field(default=None)
    max_price: Optional[float] = Field(default=None)
    features: List[str] = Field(default_factory=list)
    reason: Optional[str] = Field(default=None)


class SearchPlan(BaseModel):
    """Ordered list of search steps for execution."""

    steps: List[SearchStep] = Field(default_factory=list)


class SearchPlanner:
    """Generate robust search plans from user query and Agent-1 context."""

    def __init__(self):
        self.llm = get_chat_model()
        self.structured_llm = None
        if hasattr(self.llm, "with_structured_output"):
            try:
                self.structured_llm = self.llm.with_structured_output(SearchPlan)
            except Exception:
                self.structured_llm = None

    @staticmethod
    def _safe_category(value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        lowered = value.strip().lower()
        if lowered in ALLOWED_CATEGORIES:
            return lowered
        if "elect" in lowered or "phone" in lowered or "laptop" in lowered:
            return "electronics"
        if "jewel" in lowered or "ring" in lowered or "bracelet" in lowered:
            return "jewelery"
        if "women" in lowered or "female" in lowered or "ladies" in lowered:
            return "women's clothing"
        if "men" in lowered or "shirt" in lowered or "jacket" in lowered or "denim" in lowered:
            return "men's clothing"
        return None

    @staticmethod
    def _normalize_step(step: SearchStep) -> SearchStep:
        category = SearchPlanner._safe_category(step.category)
        features = [f.strip().lower() for f in (step.features or []) if f and f.strip()]
        return SearchStep(
            category=category,
            min_price=step.min_price,
            max_price=step.max_price,
            features=features[:6],
            reason=step.reason,
        )

    @staticmethod
    def _heuristic_plan(user_query: str, product_context: Dict[str, Any]) -> SearchPlan:
        query_lower = (user_query or "").lower()
        name = str(product_context.get("name") or "")
        features = product_context.get("features") or []
        raw_category = product_context.get("category")
        category = SearchPlanner._safe_category(raw_category)

        if not category:
            context = " ".join([query_lower, name.lower(), " ".join([str(f).lower() for f in features])])
            if any(k in context for k in ["shirt", "denim", "cotton", "jacket", "hoodie", "formal"]):
                category = "men's clothing"
            elif any(k in context for k in ["phone", "laptop", "electronics", "ssd", "monitor", "headphone"]):
                category = "electronics"

        step = SearchStep(
            category=category,
            features=[str(f).lower() for f in features if f][:4],
            reason="heuristic fallback",
        )
        return SearchPlan(steps=[step])

    def plan(
        self,
        user_query: str,
        product_context: Optional[Dict[str, Any]] = None,
        transcript_context: Optional[str] = None,
    ) -> SearchPlan:
        """Build a search plan from query + product/video context."""
        product_context = product_context or {}
        transcript_context = transcript_context or ""

        system_prompt = (
            "You are a strict product-catalog search planner.\n"
            "Create 1-3 search steps for fakestore categories only:\n"
            "electronics, jewelery, women's clothing, men's clothing.\n"
            "Prioritize precision over recall. Avoid unrelated categories.\n"
            "If video/product mentions shirts/denim/cotton/formal clothing, prefer men's clothing.\n"
            "If uncertain, return one conservative step with best category guess and optional features.\n"
        )
        user_prompt = (
            f"user_query: {user_query}\n"
            f"product_context_json: {json.dumps(product_context, ensure_ascii=True)}\n"
            f"transcript_context_snippet: {transcript_context[:2000]}\n"
        )

        try:
            if self.structured_llm is not None:
                raw_plan = self.structured_llm.invoke(
                    [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ]
                )
                normalized = [self._normalize_step(s) for s in raw_plan.steps]
                normalized = [s for s in normalized if s.category or s.features or s.min_price is not None or s.max_price is not None]
                if normalized:
                    return SearchPlan(steps=normalized[:3])
                return self._heuristic_plan(user_query, product_context)

            response = self.llm.invoke(
                [
                    {"role": "system", "content": system_prompt + "Return JSON with shape: {\"steps\": [...]} only."},
                    {"role": "user", "content": user_prompt},
                ]
            )
            parsed = json.loads(getattr(response, "content", str(response)).strip())
            steps = [self._normalize_step(SearchStep(**item)) for item in parsed.get("steps", [])]
            steps = [s for s in steps if s.category or s.features or s.min_price is not None or s.max_price is not None]
            if steps:
                return SearchPlan(steps=steps[:3])
        except Exception as e:
            logger.warning("LLM search planning failed, using heuristic plan: %s", str(e))

        return self._heuristic_plan(user_query, product_context)
