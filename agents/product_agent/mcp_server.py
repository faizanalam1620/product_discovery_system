# agents/product_agent/mcp_server.py
"""MCP server for Product Discovery Agent (simplified, no external MCP library)"""
import asyncio
import json
import sys
from typing import Optional, List
from agents.product_agent.product_api import ProductAPIClient
from agents.product_agent.formatter import ResponseFormatter
from agents.product_agent.error_handler import ErrorHandler, ProductAgentError
from agents.product_agent.planner import SearchPlanner

# Initialize components
api_client = ProductAPIClient()
formatter = ResponseFormatter()
error_handler = ErrorHandler()
planner = SearchPlanner()


class MCPServer:
    """Simple MCP server implementation using stdio"""

    async def run(self, read_stream, write_stream):
        """Run MCP server using stdio transport"""
        try:
            while True:
                # Read request line
                line = await asyncio.get_event_loop().run_in_executor(
                    None, read_stream.readline
                )
                if not line:
                    break

                try:
                    request = json.loads(line.strip())
                    response = await self.handle_request(request)

                    # Write response
                    response_str = json.dumps(response) + "\n"
                    write_stream.write(response_str)
                    write_stream.flush()
                except json.JSONDecodeError:
                    continue
        except KeyboardInterrupt:
            pass
        finally:
            await api_client.close()

    async def handle_request(self, request):
        """Handle MCP request"""
        method = request.get("method")

        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {}
                    },
                    "serverInfo": {
                        "name": "product-discovery-agent",
                        "version": "1.0.0"
                    }
                }
            }

        elif method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "result": {
                    "tools": self.get_tools()
                }
            }

        elif method == "tools/call":
            tool_name = request.get("params", {}).get("name")
            arguments = request.get("params", {}).get("arguments", {})

            try:
                result = await self.call_tool(tool_name, arguments)
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "result": {
                        "content": [{
                            "type": "text",
                            "text": json.dumps(result, indent=2)
                        }]
                    }
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": request.get("id"),
                    "error": {
                        "code": -32603,
                        "message": str(e)
                    }
                }

        else:
            return {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "error": {
                    "code": -32601,
                    "message": f"Unknown method: {method}"
                }
            }

    def get_tools(self):
        """Get available tools"""
        return [
            {
                "name": "search_products",
                "description": "Search for products in the catalog",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "category": {
                            "type": "string",
                            "description": "Product category to filter by"
                        },
                        "min_price": {
                            "type": "number",
                            "description": "Minimum price filter"
                        },
                        "max_price": {
                            "type": "number",
                            "description": "Maximum price filter"
                        },
                        "features": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "List of required features"
                        }
                    }
                }
            },
            {
                "name": "get_product_details",
                "description": "Get detailed information for a specific product",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "product_id": {
                            "type": "string",
                            "description": "Product ID to look up"
                        }
                    },
                    "required": ["product_id"]
                }
            },
            {
                "name": "recommend_by_features",
                "description": "Get product recommendations based on features",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "features": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Desired features"
                        },
                        "category": {
                            "type": "string",
                            "description": "Product category to filter by"
                        }
                    },
                    "required": ["features"]
                }
            },
            {
                "name": "plan_and_search_products",
                "description": "Use query + video product context to plan and execute one or more catalog searches",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "user_query": {
                            "type": "string",
                            "description": "Original user request"
                        },
                        "product_context": {
                            "type": "object",
                            "description": "Structured product details extracted from YouTube context"
                        },
                        "transcript_context": {
                            "type": "string",
                            "description": "Transcript/RAG context from Agent-1"
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum results to return"
                        },
                        "delegation_meta": {
                            "type": "object",
                            "description": "A2A-style delegation envelope metadata from caller"
                        }
                    },
                    "required": ["user_query"]
                }
            }
        ]

    async def call_tool(self, tool_name: str, arguments: dict):
        """Call a tool"""
        if tool_name == "search_products":
            products = await api_client.search_products(
                category=arguments.get("category"),
                min_price=arguments.get("min_price"),
                max_price=arguments.get("max_price"),
                features=arguments.get("features")
            )
            return formatter.format_search_results(products)

        elif tool_name == "get_product_details":
            product = await api_client.get_product_details(
                arguments.get("product_id")
            )
            if product:
                return formatter.format_product(product)
            else:
                return {"error": "Product not found"}

        elif tool_name == "recommend_by_features":
            products = await api_client.search_products(
                category=arguments.get("category"),
                features=arguments.get("features")
            )
            # Sort by rating
            products.sort(key=lambda x: x.get("rating", 0), reverse=True)
            return formatter.format_search_results(products[:5])

        elif tool_name == "plan_and_search_products":
            user_query = arguments.get("user_query", "")
            product_context = arguments.get("product_context", {}) or {}
            transcript_context = arguments.get("transcript_context", "") or ""
            max_results = int(arguments.get("max_results", 5) or 5)
            max_results = max(1, min(max_results, 20))
            delegation_meta = arguments.get("delegation_meta", {}) or {}

            plan = planner.plan(
                user_query=user_query,
                product_context=product_context,
                transcript_context=transcript_context,
            )

            seen_ids = set()
            merged_products = []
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
            return response

        else:
            raise ProductAgentError(-32601, f"Unknown tool: {tool_name}")


async def main():
    """Run MCP server"""
    server = MCPServer()
    await server.run(sys.stdin, sys.stdout)


if __name__ == "__main__":
    asyncio.run(main())
