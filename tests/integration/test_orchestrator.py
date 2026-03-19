# tests/integration/test_orchestrator.py
"""Integration tests for Orchestrator"""
import pytest
from orchestrator.workflow import OrchestratorWorkflow


def test_youtube_chat_workflow():
    """Test YouTube chat workflow"""
    orchestrator = OrchestratorWorkflow()
    result = orchestrator.run("What does this video say about headphones?")
    assert result["intent"] == "youtube_chat"
    assert result["final_response"] is not None


def test_product_search_workflow():
    """Test product search workflow"""
    orchestrator = OrchestratorWorkflow()
    result = orchestrator.run("Find me wireless headphones under $300")
    assert result["intent"] == "product_search"
    assert result["product_response"] is not None


def test_combined_workflow():
    """Test combined workflow"""
    orchestrator = OrchestratorWorkflow()
    result = orchestrator.run(
        "Show me similar products",
        youtube_url="https://www.youtube.com/watch?v=test"
    )
    assert result["intent"] == "combined"


def test_agent_registry():
    """Test agent registry"""
    from orchestrator.agent_registry import AgentRegistry

    registry = AgentRegistry()
    agents = registry.discover_agents()
    assert len(agents) > 0
