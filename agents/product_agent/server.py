# agents/product_agent/server.py
"""HTTP facade for Product Discovery Agent (A2A-style invoke endpoint)."""
import logging
import traceback
import json
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agents.product_agent.product_api import ProductAPIClient
from agents.product_agent.formatter import ResponseFormatter
from agents.product_agent.planner import SearchPlanner

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/product_agent.log"),
    ],
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Product Discovery Agent")

api_client = ProductAPIClient()
formatter = ResponseFormatter()
planner = SearchPlanner()


class A2AInvokeRequest(BaseModel):
    from_agent: str = Field(default="orchestrator")
    to_agent: str = Field(default="product-discovery-agent")
    action: str
    payload: Dict[str, Any] = Field(default_factory=dict)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "agent_id": "product-discovery-agent"}


@app.get("/agent_card")
async def get_agent_card():
    with open("agents/product_agent/agent_card.json", "r") as f:
        return json.load(f)


@app.post("/invoke")
async def invoke(request: A2AInvokeRequest):
    """A2A-style invoke endpoint for Product Agent capabilities."""
    try:
        action = request.action
        payload = request.payload or {}

        if action == "search_products":
            products = await api_client.search_products(
                category=payload.get("category"),
                min_price=payload.get("min_price"),
                max_price=payload.get("max_price"),
                features=payload.get("features"),
            )
            return {"status": "ok", "result": formatter.format_search_results(products)}

        if action == "get_product_details":
            product_id = payload.get("product_id")
            if not product_id:
                raise HTTPException(status_code=400, detail="product_id is required")
            product = await api_client.get_product_details(str(product_id))
            return {"status": "ok", "result": formatter.format_product(product) if product else None}

        if action == "recommend_by_features":
            products = await api_client.search_products(
                category=payload.get("category"),
                features=payload.get("features"),
            )
            products.sort(key=lambda x: x.get("rating", 0), reverse=True)
            return {"status": "ok", "result": formatter.format_search_results(products[:5])}

        if action == "plan_and_search_products":
            user_query = payload.get("user_query", "")
            if not user_query:
                raise HTTPException(status_code=400, detail="user_query is required")

            product_context = payload.get("product_context", {}) or {}
            transcript_context = payload.get("transcript_context", "") or ""
            max_results = int(payload.get("max_results", 5) or 5)
            max_results = max(1, min(max_results, 20))
            delegation_meta = payload.get("delegation_meta", {}) or {}

            plan = planner.plan(
                user_query=user_query,
                product_context=product_context,
                transcript_context=transcript_context,
            )

            seen_ids = set()
            merged_products: List[Dict[str, Any]] = []
            steps_executed = []
            for step in plan.steps[:3]:
                products = await api_client.search_products(
                    category=step.category,
                    min_price=step.min_price,
                    max_price=step.max_price,
                    features=step.features or None,
                )
                steps_executed.append(
                    {
                        "category": step.category,
                        "min_price": step.min_price,
                        "max_price": step.max_price,
                        "features": step.features,
                        "reason": step.reason,
                        "returned": len(products),
                    }
                )

                for product in products:
                    product_id = str(product.get("product_id", ""))
                    if not product_id or product_id in seen_ids:
                        continue
                    seen_ids.add(product_id)
                    merged_products.append(product)
                    if len(merged_products) >= max_results:
                        break
                if len(merged_products) >= max_results:
                    break

            response = formatter.format_search_results(merged_products[:max_results])
            response["plan"] = {"steps": steps_executed}
            response["delegation"] = delegation_meta
            return {"status": "ok", "result": response}

        raise HTTPException(status_code=400, detail=f"Unknown action: {action}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Product Agent invoke error: %s", str(e))
        logger.error("Traceback: %s", traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")

