# tests/unit/test_agent_registry.py
"""Unit tests for agent registry"""
import pytest
from orchestrator.agent_registry import AgentRegistry


def test_discover_agents():
    """Test discovering agents from agent cards"""
    registry = AgentRegistry()
    agents = registry.discover_agents()
    assert len(agents) > 0
    agent_ids = [a.agent_id for a in agents]
    assert "youtube-review-agent" in agent_ids
    assert "product-discovery-agent" in agent_ids


def test_get_agent_by_id():
    """Test getting agent by ID"""
    registry = AgentRegistry()
    agent = registry.get_agent("youtube-review-agent")
    assert agent is not None
    assert agent.agent_id == "youtube-review-agent"
    assert "chat" in agent.capabilities


def test_get_agent_capabilities():
    """Test getting agent capabilities"""
    registry = AgentRegistry()
    agent = registry.get_agent("youtube-review-agent")
    assert "chat" in agent.capabilities
    assert "extract_product" in agent.capabilities


def test_get_agents_by_capability():
    """Test getting agents by capability"""
    registry = AgentRegistry()
    agents = registry.get_agents_by_capability("chat")
    assert len(agents) > 0
    assert "chat" in agents[0].capabilities


def test_list_all_capabilities():
    """Test listing all capabilities"""
    registry = AgentRegistry()
    capabilities = registry.list_all_capabilities()
    assert len(capabilities) > 0
    assert isinstance(capabilities, list)
