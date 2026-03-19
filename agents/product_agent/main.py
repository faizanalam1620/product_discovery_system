# agents/product_agent/main.py
"""Main entry point for Product Discovery Agent HTTP service."""
import uvicorn

from agents.product_agent.server import app
from core.config import Config


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=Config.PRODUCT_AGENT_PORT,
        log_level="info",
    )
