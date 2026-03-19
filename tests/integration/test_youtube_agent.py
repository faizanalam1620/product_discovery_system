# tests/integration/test_youtube_agent.py
"""Integration tests for YouTube Agent"""
import pytest
from httpx import AsyncClient
from agents.youtube_agent.server import app


@pytest.mark.asyncio
async def test_health_check():
    """Test health check endpoint"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
        assert response.json()["agent_id"] == "youtube-review-agent"


@pytest.mark.asyncio
async def test_get_agent_card():
    """Test getting agent card"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/agent_card")
        assert response.status_code == 200
        assert response.json()["agent_id"] == "youtube-review-agent"


@pytest.mark.asyncio
async def test_process_video_invalid_url():
    """Test processing invalid video URL"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post("/process_video", json={"url": "https://example.com/not-youtube"})
        assert response.status_code == 400


@pytest.mark.asyncio
async def test_chat_video_not_found():
    """Test chatting with non-existent video"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/chat",
            json={"video_id": "nonexistent", "question": "What is this about?"}
        )
        assert response.status_code == 404
