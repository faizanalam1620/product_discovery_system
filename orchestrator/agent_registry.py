# orchestrator/agent_registry.py
"""Agent registry for discovering and managing agents"""
import json
import os
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class AgentInfo:
    """Information about an agent"""
    agent_id: str
    name: str
    version: str
    description: str
    capabilities: List[str]
    endpoints: Dict[str, str]
    mcp_config: Optional[Dict[str, Any]] = None


class AgentRegistry:
    """Registry for discovering and managing agents"""

    def __init__(self, agent_card_dir: Optional[str] = None):
        if agent_card_dir is None:
            # Default to agents directory
            # Calculate base directory relative to this file's location
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            agent_card_dir = os.path.join(base_dir, "agents")

            # If the calculated path doesn't exist, try an alternative path
            if not os.path.exists(agent_card_dir):
                # Check if we're in the product_discovery_system directory
                current_dir = os.getcwd()
                alt_path = os.path.join(current_dir, "agents")
                if os.path.exists(alt_path):
                    agent_card_dir = alt_path

        self.agent_card_dir = agent_card_dir
        self._agents: Dict[str, AgentInfo] = {}

    def discover_agents(self) -> List[AgentInfo]:
        """Discover all agents by reading agent cards"""
        if self._agents:
            return list(self._agents.values())

        for root, dirs, files in os.walk(self.agent_card_dir):
            if "agent_card.json" in files:
                card_path = os.path.join(root, "agent_card.json")
                try:
                    with open(card_path, "r") as f:
                        card = json.load(f)

                    agent = AgentInfo(
                        agent_id=card["agent_id"],
                        name=card["name"],
                        version=card.get("version", "1.0.0"),
                        description=card.get("description", ""),
                        capabilities=card.get("capabilities", []),
                        endpoints=card.get("endpoints", {}),
                        mcp_config=card.get("mcp_config")
                    )

                    self._agents[agent.agent_id] = agent

                except Exception as e:
                    print(f"Failed to load agent card from {card_path}: {e}")

        return list(self._agents.values())

    def get_agent(self, agent_id: str) -> Optional[AgentInfo]:
        """Get agent by ID"""
        if not self._agents:
            self.discover_agents()
        return self._agents.get(agent_id)

    def get_agents_by_capability(self, capability: str) -> List[AgentInfo]:
        """Get all agents that have a specific capability"""
        if not self._agents:
            self.discover_agents()
        return [a for a in self._agents.values() if capability in a.capabilities]

    def list_all_capabilities(self) -> List[str]:
        """List all unique capabilities across all agents"""
        if not self._agents:
            self.discover_agents()
        capabilities = set()
        for agent in self._agents.values():
            capabilities.update(agent.capabilities)
        return sorted(capabilities)
