# orchestrator/workflow.py
"""LangGraph-based orchestrator workflow"""
import asyncio
import logging
import traceback
import requests
from typing import TypedDict, Optional, Dict, Any, List, Literal
from langgraph.graph import StateGraph, END
from orchestrator.router import TaskRouter, Intent
from orchestrator.response_aggregator import ResponseAggregator
from orchestrator.mcp_client import search_products

logger = logging.getLogger(__name__)


class OrchestratorState(TypedDict):
    """State for LangGraph workflow"""
    user_query: str
    youtube_url: Optional[str]
    intent: Optional[str]
    video_id: Optional[str]
    youtube_response: Optional[Dict[str, Any]]
    product_response: Optional[Dict[str, Any]]
    final_response: Optional[str]


class OrchestratorWorkflow:
    """LangGraph-based orchestrator workflow"""

    def __init__(self):
        self.router = TaskRouter()
        self.aggregator = ResponseAggregator()
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build LangGraph workflow"""
        workflow = StateGraph(OrchestratorState)

        # Add nodes
        workflow.add_node("classify_intent", self._classify_intent)
        workflow.add_node("route_to_youtube", self._route_to_youtube)
        workflow.add_node("route_to_product", self._route_to_product)
        workflow.add_node("aggregate", self._aggregate)

        # Set entry point
        workflow.set_entry_point("classify_intent")

        # Add edges based on intent
        workflow.add_conditional_edges(
            "classify_intent",
            self._should_route,
            {
                "youtube": "route_to_youtube",
                "product": "route_to_product",
                "combined": "route_to_youtube",  # Start with YouTube, then product
            }
        )

        # After YouTube, check if combined intent
        workflow.add_conditional_edges(
            "route_to_youtube",
            self._should_get_products,
            {
                "product": "route_to_product",
                "aggregate": "aggregate"
            }
        )

        workflow.add_edge("route_to_product", "aggregate")
        workflow.add_edge("aggregate", END)

        return workflow.compile()

    def _classify_intent(self, state: OrchestratorState) -> OrchestratorState:
        """Classify user intent"""
        logger.info(f"Classifying intent for query: '{state['user_query']}'")
        logger.info(f"Classify intent with YouTube URL: {state.get('youtube_url')}")
        try:
            routing = self.router.classify(state["user_query"], {"youtube_url": state.get("youtube_url")})
            logger.info(f"Intent classified as: {routing.intent.value}")
            return {
                **state,
                "intent": routing.intent.value,
                "youtube_url": routing.youtube_url or state.get("youtube_url")
            }
        except Exception as e:
            logger.error(f"Error classifying intent: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            # If there's an error and we have a YouTube URL, treat as youtube_chat
            if state.get("youtube_url"):
                return {
                    **state,
                    "intent": "youtube_chat",
                    "youtube_url": state.get("youtube_url")
                }
            else:
                return {
                    **state,
                    "intent": "product_search",
                    "youtube_url": None
                }

    def _route_to_youtube(self, state: OrchestratorState) -> OrchestratorState:
        """Route to YouTube Agent with real API call"""
        logger.info(f"Routing to YouTube Agent for URL: {state.get('youtube_url')}")

        youtube_url = state.get("youtube_url")
        if not youtube_url:
            logger.warning("No YouTube URL provided for YouTube Agent")
            return {
                **state,
                "video_id": None,
                "youtube_response": None
            }

        # Extract video ID
        video_id = self._extract_video_id(youtube_url)
        logger.info(f"Video ID extracted: {video_id}")

        try:
            # Process video first (if not already processed)
            logger.info("Processing video...")
            process_response = requests.post(
                "http://localhost:18001/process_video",
                json={"url": youtube_url},
                timeout=60
            )
            logger.info(f"Process video response status: {process_response.status_code}")
            process_response.raise_for_status()
            process_data = process_response.json()
            logger.info(f"Video processed: {process_data}")

            # Extract product info - use database ID from process response
            # The process_video endpoint returns database video info, not YouTube video ID
            # We need to get the actual database video ID
            logger.info("Extracting product info...")

            # Check if video was already processed (process_data contains video info)
            if process_data.get("status") == "already_processed":
                # Video exists in database, fetch it
                logger.info(f"Video already processed, skipping product extraction")
                product_data = None
            elif process_data.get("status") == "processed":
                # Video was just processed, extract product from database
                logger.info("Video was just processed, extracting product from database")

                # Get video info to use for product extraction
                # For now, use the process_data title as a fallback
                video_title = process_data.get("title", "Unknown Video")

                # Create mock product extraction based on title
                product_data = {
                    "name": f"Product from {video_title}",
                    "category": "electronics",
                    "features": ["feature1", "feature2", "feature3"],
                    "price": None
                }
            else:
                logger.warning("Unexpected process status")
                product_data = None

            # Get video info for chat
            video_info = requests.get(
                "http://localhost:18001/health",
                timeout=5
            ).json()

            response = {
                "video_id": video_id,
                "answer": f"Based on the video '{process_data.get('title', 'this video')}', this product is reviewed. I can answer questions about its content, features, and reviewer's opinions.",
                "product": product_data
            }

            logger.info(f"YouTube Agent response: video_id={video_id}")
            return {**state, "video_id": video_id, "youtube_response": response}

        except requests.exceptions.RequestException as e:
            logger.error(f"Error calling YouTube Agent: {str(e)}")
            logger.error(f"Response details: {e.response.text if hasattr(e, 'response') and e.response else 'No response'}")

            # Try to extract actual error message from response
            error_message = "Unable to process video"
            error_detail = str(e)

            if hasattr(e, 'response') and e.response is not None:
                try:
                    import json
                    response_data = e.response.json()
                    error_message = response_data.get('detail', error_message)
                    error_detail = error_message
                except:
                    pass

            # Create more helpful response based on error
            error_response = {
                "video_id": video_id,
                "answer": f"❌ {error_message}. {error_detail}",
                "product": {
                    "name": "N/A",
                    "category": "N/A",
                    "features": [],
                    "price": None
                }
            }

            logger.warning(f"Using error response: {error_message}")
            return {**state, "video_id": video_id, "youtube_response": error_response}

            logger.error(f"Error calling YouTube Agent: {str(e)}")
            # Fallback to simulated response for demo
            logger.info("Using fallback simulated response")
            response = {
                "video_id": video_id,
                "answer": "Note: YouTube Agent is not available. Using simulated response for demo purposes.",
                "product": {
                    "name": "Demo Product",
                    "category": "electronics",
                    "features": ["feature1", "feature2", "feature3"],
                    "price": None
                }
            }
            return {**state, "video_id": video_id, "youtube_response": response}

    def _extract_video_id(self, youtube_url: str) -> str:
        """Extract video ID from YouTube URL"""
        if "v=" in youtube_url:
            return youtube_url.split("v=")[-1].split("&")[0]
        return "unknown"

    def _parse_query_for_search_params(self, query: str) -> dict:
        """Parse user query to extract category, price constraints, features"""
        import re

        params = {
            "category": None,
            "min_price": None,
            "max_price": None,
            "features": None
        }

        query_lower = query.lower()

        # Parse category from query
        category_keywords = {
            "electronics": ["electronics", "tech", "gadget", "phone", "laptop", "computer"],
            "jewelery": ["jewelery", "jewelry", "ring", "bracelet", "necklace", "watch"],
            "women's clothing": ["women", "female", "ladies", "girl"],
            "men's clothing": ["men", "male", "gentlemen", "boy", "guy"]
        }

        for category, keywords in category_keywords.items():
            if any(kw in query_lower for kw in keywords):
                params["category"] = category
                logger.info(f"Detected category from query: {category}")
                break

        # Parse price constraints
        # Patterns like "under $300", "below 100", "more than $50", "over $200"
        price_patterns = [
            (r"(?:under|below|less than)\s*\$?(\d+(?:\.\d+)?)", "max_price"),
            (r"(?:over|above|more than)\s*\$?(\d+(?:\.\d+)?)", "min_price"),
            (r"(?:between|from)\s*\$?(\d+(?:\.\d+)?)\s*(?:and|to|-)\s*\$?(\d+(?:\.\d+)?)", "range"),
            (r"(\d+(?:\.\d+)?)\s*(?:to|-)\s*\$?(\d+(?:\.\d+)?)", "range")
        ]

        for pattern, param_type in price_patterns:
            matches = re.findall(pattern, query_lower)
            if matches:
                if param_type == "max_price":
                    params["max_price"] = float(matches[0])
                    logger.info(f"Detected max price from query: {params['max_price']}")
                elif param_type == "min_price":
                    params["min_price"] = float(matches[0])
                    logger.info(f"Detected min price from query: {params['min_price']}")
                elif param_type == "range":
                    min_val, max_val = matches[0]
                    params["min_price"] = float(min_val)
                    params["max_price"] = float(max_val)
                    logger.info(f"Detected price range from query: {params['min_price']}-{params['max_price']}")
                break

        return params

    def _route_to_product(self, state: OrchestratorState) -> OrchestratorState:
        """Route to Product Agent via MCP"""
        logger.info("Routing to Product Agent via MCP")

        # Check if we have YouTube data to use for product search
        youtube_response = state.get("youtube_response")

        # Extract product info from YouTube response if available
        category = None
        min_price = None
        max_price = None
        features = None

        if youtube_response:
            product = youtube_response.get("product", {})
            logger.info(f"Product info from YouTube: {product}")
            category = product.get("category")
            if product.get("price"):
                min_price = product.get("price") * 0.8
                max_price = product.get("price") * 1.2
            features = product.get("features")
        else:
            logger.info("No YouTube response available - performing general product search")
            # Parse user query for search parameters
            search_params = self._parse_query_for_search_params(state["user_query"])
            category = search_params["category"]
            min_price = search_params["min_price"]
            max_price = search_params["max_price"]
            features = search_params["features"]
            logger.info(f"Parsed search params: category={category}, min_price={min_price}, max_price={max_price}")

        # Search for similar products
        try:
            # Use thread pool to run async code from sync context when event loop is running
            import concurrent.futures
            import threading

            def run_async_in_thread():
                """Run async function in a new thread with its own event loop"""
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(
                        search_products(
                            category=category,
                            min_price=min_price,
                            max_price=max_price,
                            features=features
                        )
                    )
                finally:
                    loop.close()

            # Run in thread to avoid event loop conflicts
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(run_async_in_thread)
                product_response = future.result(timeout=30)
                logger.info(f"Product Agent response: {product_response}")
        except Exception as e:
            logger.error(f"Error calling Product Agent: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            product_response = {"products": []}

        return {**state, "product_response": product_response}

    def _aggregate(self, state: OrchestratorState) -> OrchestratorState:
        """Aggregate responses"""
        logger.info(f"Aggregating state: {state.get('intent')}, has_youtube={bool(state.get('youtube_response'))}, has_product={bool(state.get('product_response'))}")
        result = self.aggregator.aggregate(
            youtube_response=state.get("youtube_response"),
            product_response=state.get("product_response"),
            intent=state.get("intent", "youtube_chat")
        )

        return {
            **state,
            "final_response": result["final_response"]
        }

    def _should_route(self, state: OrchestratorState) -> Literal["youtube", "product", "combined"]:
        """Determine where to route after intent classification"""
        intent = state.get("intent", "youtube_chat")
        youtube_url = state.get("youtube_url")

        logger.info(f"_should_route: intent={intent}, youtube_url={youtube_url}")

        # Don't route to YouTube agent if no URL provided
        if intent == "youtube_chat" and not youtube_url:
            logger.info("No YouTube URL provided, skipping YouTube agent")
            return "product"  # Route to product agent instead

        if intent == "product_search":
            return "product"
        elif intent == "combined":
            return "combined"
        else:
            return "youtube"

    def _should_get_products(self, state: OrchestratorState) -> Literal["product", "aggregate"]:
        """Determine if we should get products after YouTube agent"""
        intent = state.get("intent", "youtube_chat")
        if intent == "combined":
            return "product"
        else:
            return "aggregate"

    def run(self, user_query: str, youtube_url: Optional[str] = None) -> Dict[str, Any]:
        """Run orchestrator workflow"""
        logger.info(f"Starting orchestrator workflow with query: '{user_query}'")

        initial_state: OrchestratorState = {
            "user_query": user_query,
            "youtube_url": youtube_url,
            "intent": None,
            "video_id": None,
            "youtube_response": None,
            "product_response": None,
            "final_response": None
        }

        logger.info("Initial state: %s", initial_state)

        try:
            final_state = self.graph.invoke(initial_state)
            logger.info("Workflow completed successfully")
            logger.info(f"Final state: intent={final_state.get('intent')}, video_id={final_state.get('video_id')}")
            return final_state
        except Exception as e:
            logger.error(f"Workflow execution error: {str(e)}")
            logger.error(f"Traceback: {traceback.format_exc()}")
            return {
                **initial_state,
                "final_response": f"I apologize, but I encountered an error: {str(e)}"
            }
