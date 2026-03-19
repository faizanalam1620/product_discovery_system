# orchestrator/workflow.py
"""LangGraph-based orchestrator workflow"""
import asyncio
import logging
import traceback
import requests
import re
from typing import TypedDict, Optional, Dict, Any, List, Literal
from langgraph.graph import StateGraph, END
from orchestrator.router import TaskRouter, Intent
from orchestrator.response_aggregator import ResponseAggregator
from orchestrator.mcp_client import search_products, plan_and_search_products
from orchestrator.agent_registry import AgentRegistry

logger = logging.getLogger(__name__)

HTTP_CONNECT_TIMEOUT_SECONDS = 15
HTTP_READ_TIMEOUT_SECONDS = 300  # 5 minutes
HTTP_TIMEOUT = (HTTP_CONNECT_TIMEOUT_SECONDS, HTTP_READ_TIMEOUT_SECONDS)
MCP_SEARCH_TIMEOUT_SECONDS = 300  # 5 minutes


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
        self.registry = AgentRegistry()
        self.youtube_agent_base_url = "http://localhost:18001"
        self.product_mcp_command = "python"
        self.product_mcp_args = ["-m", "agents.product_agent.mcp_server"]
        self._resolve_agents_from_registry()
        self.graph = self._build_graph()

    def _resolve_agents_from_registry(self) -> None:
        """Resolve agent connection details from discovered agent cards."""
        try:
            agents = self.registry.discover_agents()
            if not agents:
                logger.warning("No agent cards discovered; using default local endpoints.")
                return

            youtube_candidates = self.registry.get_agents_by_capability("chat")
            for agent in youtube_candidates:
                http_endpoint = agent.endpoints.get("http")
                if http_endpoint:
                    self.youtube_agent_base_url = http_endpoint.rstrip("/")
                    break

            product_agent = self.registry.get_agent("product-discovery-agent")
            if product_agent and product_agent.mcp_config:
                self.product_mcp_command = product_agent.mcp_config.get("command", self.product_mcp_command)
                self.product_mcp_args = product_agent.mcp_config.get("args", self.product_mcp_args)

            logger.info(
                "Resolved agents from registry: youtube_base_url=%s, product_mcp=%s %s",
                self.youtube_agent_base_url,
                self.product_mcp_command,
                self.product_mcp_args,
            )
        except Exception as e:
            logger.warning("Failed to resolve agents from registry, using defaults: %s", str(e))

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
                "aggregate": "aggregate",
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
            # Step 1: Process video if not already processed
            logger.info("Processing video (if needed)...")
            process_response = requests.post(
                f"{self.youtube_agent_base_url}/invoke",
                json={
                    "from_agent": "orchestrator",
                    "to_agent": "youtube-review-agent",
                    "action": "process_video",
                    "payload": {"url": youtube_url},
                },
                timeout=HTTP_TIMEOUT,
            )
            logger.info(f"Process video response status: {process_response.status_code}")
            process_response.raise_for_status()
            process_data = process_response.json()
            logger.info(f"Video processed: {process_data}")

            video_title = process_data.get("title", "Unknown Video")
            logger.info(f"Video title: {video_title}")

            # Step 2: Call /chat endpoint to answer the user's question using RAG
            logger.info(f"Calling /chat endpoint with query: '{state['user_query']}'")
            chat_response = requests.post(
                f"{self.youtube_agent_base_url}/invoke",
                json={
                    "from_agent": "orchestrator",
                    "to_agent": "youtube-review-agent",
                    "action": "chat",
                    "payload": {
                        "video_id": video_id,
                        "question": state["user_query"],
                    },
                },
                timeout=HTTP_TIMEOUT,
            )
            logger.info(f"Chat response status: {chat_response.status_code}")
            chat_response.raise_for_status()
            chat_data = chat_response.json()
            logger.info(f"Chat response: {chat_data}")

            combined_product_response = None
            # Step 3: For combined intent, let Agent-1 delegate to Agent-2 via MCP
            product_data = None
            if state.get("intent") == "combined":
                logger.info("Requesting similar products via YouTube Agent MCP delegation...")
                try:
                    similar_response = requests.post(
                        f"{self.youtube_agent_base_url}/invoke",
                        json={
                            "from_agent": "orchestrator",
                            "to_agent": "youtube-review-agent",
                            "action": "similar_products",
                            "payload": {
                                "video_id": video_id,
                                "query": state["user_query"],
                                "max_results": 10,
                            },
                        },
                        timeout=HTTP_TIMEOUT,
                    )
                    similar_response.raise_for_status()
                    similar_data = similar_response.json()
                    product_data = similar_data.get("product")
                    combined_product_response = {
                        "products": similar_data.get("products", []),
                        "total": similar_data.get("total", 0),
                        "source": similar_data.get("source", "none"),
                        "plan": similar_data.get("plan", {}),
                        "delegation": similar_data.get("delegation", {}),
                    }
                    logger.info("Similar products delegated response received: total=%s", combined_product_response.get("total"))
                except Exception as e:
                    logger.warning("Failed to fetch similar products via YouTube Agent delegation: %s", str(e))
                    # Fallback: still try extracting product context for orchestrator-side MCP route
                    try:
                        product_response = requests.post(
                            f"{self.youtube_agent_base_url}/invoke",
                            json={
                                "from_agent": "orchestrator",
                                "to_agent": "youtube-review-agent",
                                "action": "extract_product",
                                "payload": {"video_id": video_id},
                            },
                            timeout=HTTP_TIMEOUT,
                        )
                        product_response.raise_for_status()
                        product_data = product_response.json()
                        logger.info("Fallback product extraction succeeded for orchestrator-side delegation.")
                    except Exception as extract_error:
                        logger.warning("Fallback product extraction failed: %s", str(extract_error))
                        product_data = None

            # Create response with RAG answer
            response = {
                "video_id": video_id,
                "title": video_title,
                "answer": chat_data.get("answer", "No response from RAG pipeline"),
                "sources": chat_data.get("sources", []),
                "product": product_data
            }

            logger.info(f"YouTube Agent response: video_id={video_id}")
            return {
                **state,
                "video_id": video_id,
                "youtube_response": response,
                "product_response": combined_product_response if state.get("intent") == "combined" else state.get("product_response"),
            }

        except requests.exceptions.RequestException as e:
            logger.error(f"Error calling YouTube Agent: {str(e)}")
            if hasattr(e, 'response') and e.response is not None:
                logger.error(f"Response details: {e.response.text}")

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

            # Create error response
            error_response = {
                "video_id": video_id,
                "title": None,
                "error": error_message,
                "answer": f"Unable to process the YouTube video: {error_message}",
                "sources": [],
                "product": None
            }

            logger.warning(f"Using error response: {error_message}")
            return {**state, "video_id": video_id, "youtube_response": error_response}

    def _extract_video_id(self, youtube_url: str) -> str:
        """Extract video ID from YouTube URL"""
        if "v=" in youtube_url:
            return youtube_url.split("v=")[-1].split("&")[0]
        return "unknown"

    def _parse_query_for_search_params(self, query: str) -> dict:
        """Parse user query to extract category, price constraints, features"""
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

    def _normalize_catalog_category(
        self,
        raw_category: Optional[str],
        user_query: str,
        youtube_answer: Optional[str] = None,
        product_name: Optional[str] = None,
    ) -> Optional[str]:
        """Map free-form product categories to FakeStore-compatible categories."""
        canonical = {"electronics", "jewelery", "women's clothing", "men's clothing"}
        if raw_category and raw_category.strip().lower() in canonical:
            return raw_category.strip().lower()

        context = " ".join(
            [
                user_query or "",
                youtube_answer or "",
                product_name or "",
            ]
        ).lower()

        if not context.strip():
            return None

        categories = {
            "electronics": {"laptop", "phone", "camera", "electronics", "ssd", "monitor", "tablet", "headphone"},
            "jewelery": {"jewel", "jewelry", "jewelery", "ring", "bracelet", "necklace", "gold", "silver"},
            "women's clothing": {"women", "woman", "female", "ladies", "dress", "skirt", "blouse"},
            "men's clothing": {"men", "man", "male", "shirt", "t-shirt", "tee", "jacket", "hoodie", "clothing", "apparel", "fashion", "denim", "cotton", "formal", "pants", "trouser", "chinos"},
        }

        scores = {key: 0 for key in categories}
        for category, keywords in categories.items():
            for kw in keywords:
                if re.search(rf"\b{re.escape(kw)}s?\b", context):
                    scores[category] += 1

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        best_category, best_score = ranked[0]
        if best_score > 0:
            return best_category
        return None

    def _extract_feature_hints(self, text: Optional[str]) -> Optional[List[str]]:
        """Extract lightweight keyword hints used to post-filter catalog results."""
        if not text:
            return None

        lowered = text.lower()
        hints = []
        keyword_groups = [
            "shirt",
            "t-shirt",
            "jacket",
            "hoodie",
            "dress",
            "denim",
            "cotton",
            "wireless",
            "noise cancelling",
            "gaming",
            "ssd",
            "monitor",
        ]
        for kw in keyword_groups:
            if kw in lowered:
                hints.append(kw)
        return hints or None

    def _refine_products_for_similarity(
        self,
        products: List[Dict[str, Any]],
        category: Optional[str],
        user_query: str,
        youtube_response: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Keep only products that are plausibly similar to the video context."""
        if not products:
            return []

        context_text = " ".join(
            [
                user_query or "",
                (youtube_response or {}).get("answer", "") or "",
                str(((youtube_response or {}).get("product") or {}).get("name", "")),
                " ".join(((youtube_response or {}).get("product") or {}).get("features") or []),
            ]
        ).lower()

        clothing_focus_terms = {"shirt", "t-shirt", "tee", "jacket", "hoodie", "dress", "cotton", "denim", "formal", "casual", "clothing"}
        clothing_exclude_terms = {"backpack", "laptop", "hard drive", "monitor", "ssd", "bracelet", "necklace", "ring", "jewel"}

        feature_hints = self._extract_feature_hints(context_text) or []
        relevant_terms = {term for term in feature_hints if len(term) >= 4}
        relevant_terms.update({"shirt", "t-shirt", "cotton", "denim"} if any(t in context_text for t in ["shirt", "cotton", "denim"]) else set())

        refined = []
        for product in products:
            haystack = f"{product.get('name', '')} {product.get('category', '')}".lower()

            if category in {"men's clothing", "women's clothing"}:
                if any(term in haystack for term in clothing_exclude_terms):
                    continue
                if any(term in context_text for term in clothing_focus_terms):
                    if not any(term in haystack for term in clothing_focus_terms):
                        continue

            if relevant_terms:
                if not any(term in haystack for term in relevant_terms):
                    # Keep broad clothing matches even if feature terms are sparse.
                    if category in {"men's clothing", "women's clothing"} and "clothing" in haystack:
                        pass
                    else:
                        continue

            refined.append(product)

        return refined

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
            product = youtube_response.get("product")
            if product:
                logger.info(f"Product info from YouTube: {product}")
                category = self._normalize_catalog_category(
                    raw_category=product.get("category"),
                    user_query=state["user_query"],
                    youtube_answer=youtube_response.get("answer"),
                    product_name=product.get("name"),
                )
                if product.get("price"):
                    min_price = product.get("price") * 0.8
                    max_price = product.get("price") * 1.2
                features = product.get("features")
                if not features:
                    features = self._extract_feature_hints(youtube_response.get("answer"))
            else:
                logger.info("No structured product extracted from YouTube; falling back to query-derived filters.")
                search_params = self._parse_query_for_search_params(state["user_query"])
                category = search_params["category"]
                min_price = search_params["min_price"]
                max_price = search_params["max_price"]
                features = search_params["features"]
                if not category:
                    category = self._normalize_catalog_category(
                        raw_category=None,
                        user_query=state["user_query"],
                        youtube_answer=youtube_response.get("answer"),
                    )
                if not features:
                    features = self._extract_feature_hints(youtube_response.get("answer"))
        else:
            logger.info("No YouTube response available - performing general product search")
            # Parse user query for search parameters
            search_params = self._parse_query_for_search_params(state["user_query"])
            category = search_params["category"]
            min_price = search_params["min_price"]
            max_price = search_params["max_price"]
            features = search_params["features"]
            logger.info(f"Parsed search params: category={category}, min_price={min_price}, max_price={max_price}")

        if state.get("intent") == "combined" and not any([category, min_price, max_price, features]):
            logger.warning("Combined intent had no inferred product constraints; returning empty product set to avoid noisy catalog dump.")
            return {
                **state,
                "product_response": {
                    "products": [],
                    "total": 0,
                    "source": "none",
                },
            }

        # Search for similar products
        try:
            # Use thread pool to run async code from sync context when event loop is running
            import concurrent.futures

            def run_async_in_thread(cat, min_p, max_p, feats, use_planner):
                """Run async function in a new thread with its own event loop"""
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    if use_planner and state.get("intent") == "combined" and youtube_response:
                        delegation_meta = {
                            "from_agent": "youtube-review-agent",
                            "to_agent": "product-discovery-agent",
                            "mode": "mcp",
                            "intent": "similar_products",
                            "video_id": state.get("video_id"),
                        }
                        return loop.run_until_complete(
                            plan_and_search_products(
                                user_query=state["user_query"],
                                product_context=youtube_response.get("product") or {},
                                transcript_context=youtube_response.get("answer") or "",
                                max_results=10,
                                delegation_meta=delegation_meta,
                                command=self.product_mcp_command,
                                args=self.product_mcp_args,
                            )
                        )
                    return loop.run_until_complete(
                        search_products(
                            category=cat,
                            min_price=min_p,
                            max_price=max_p,
                            features=feats,
                            command=self.product_mcp_command,
                            args=self.product_mcp_args,
                        )
                    )
                finally:
                    loop.close()

            def search_with_timeout(cat, min_p, max_p, feats, use_planner=False):
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(run_async_in_thread, cat, min_p, max_p, feats, use_planner)
                    return future.result(timeout=MCP_SEARCH_TIMEOUT_SECONDS)

            # Run in thread to avoid event loop conflicts
            product_response = search_with_timeout(
                category,
                min_price,
                max_price,
                features,
                use_planner=bool(state.get("intent") == "combined" and youtube_response),
            )
            product_response["products"] = self._refine_products_for_similarity(
                product_response.get("products", []),
                category=category,
                user_query=state["user_query"],
                youtube_response=youtube_response,
            )
            product_response["total"] = len(product_response.get("products", []))
            logger.info(f"Product Agent response: {product_response}")

            # Robust fallback for combined intent: progressively relax filters to avoid empty noisy responses.
            has_products = bool(product_response and product_response.get("products"))
            if state.get("intent") == "combined" and not has_products:
                fallback_attempts = []
                if features:
                    fallback_attempts.append((category, min_price, max_price, None, "removed feature filter"))
                if min_price is not None or max_price is not None:
                    fallback_attempts.append((category, None, None, None, "removed price + feature filters"))
                if category:
                    fallback_attempts.append((None, None, None, None, "broad catalog fallback without category"))

                for cat, min_p, max_p, feats, reason in fallback_attempts:
                    logger.info("Retrying Product Agent search (%s): category=%s min=%s max=%s features=%s", reason, cat, min_p, max_p, feats)
                    candidate = search_with_timeout(cat, min_p, max_p, feats, use_planner=False)
                    candidate["products"] = self._refine_products_for_similarity(
                        candidate.get("products", []),
                        category=cat,
                        user_query=state["user_query"],
                        youtube_response=youtube_response,
                    )
                    candidate["total"] = len(candidate.get("products", []))
                    if candidate and candidate.get("products"):
                        product_response = candidate
                        logger.info("Product Agent fallback search succeeded with %d products", len(candidate.get("products", [])))
                        break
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

    def _should_route(self, state: OrchestratorState) -> Literal["youtube", "product", "combined", "aggregate"]:
        """Determine where to route after intent classification"""
        intent = state.get("intent", "youtube_chat")
        youtube_url = state.get("youtube_url")

        logger.info(f"_should_route: intent={intent}, youtube_url={youtube_url}")

        # Don't route to agent calls if no URL is provided for video-dependent intents.
        if intent in {"youtube_chat", "combined"} and not youtube_url:
            logger.info("No YouTube URL provided for video-dependent intent. Returning friendly prompt.")
            return "aggregate"

        if intent == "product_search":
            return "product"
        elif intent == "combined":
            return "combined"
        else:
            return "youtube"

    def _should_get_products(self, state: OrchestratorState) -> Literal["product", "aggregate"]:
        """Determine if we should get products after YouTube agent"""
        intent = state.get("intent", "youtube_chat")
        if intent != "combined":
            return "aggregate"

        # If combined response already includes delegated product results from Agent-1,
        # skip orchestrator-side product routing.
        if state.get("product_response") is not None:
            return "aggregate"

        youtube_response = state.get("youtube_response") or {}

        # If YouTube processing failed, skip product discovery fallback noise.
        if youtube_response.get("error"):
            return "aggregate"

        return "product"

    def run(self, user_query: str, youtube_url: Optional[str] = None) -> Dict[str, Any]:
        """Run orchestrator workflow"""
        logger.info(f"Starting orchestrator workflow with query: '{user_query}'")
        # Refresh routing targets from agent cards at call-time.
        self._resolve_agents_from_registry()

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
