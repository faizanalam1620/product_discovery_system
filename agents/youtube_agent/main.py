# agents/youtube_agent/main.py
"""Main entry point for YouTube Agent"""
from agents.youtube_agent.server import app
import uvicorn
from core.config import Config

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=Config.YOUTUBE_AGENT_PORT,
        log_level="info"
    )
