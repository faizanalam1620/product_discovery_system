# tests/demo.py
"""Demonstration script for federated multi-agent system"""
import asyncio
import time
import requests


def print_section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)


def demo_youtube_agent():
    """Demonstrate YouTube Agent capabilities"""
    print_section("1. YouTube Agent Demo")

    base_url = "http://localhost:18001"

    # Health check
    print("\n[+] Checking YouTube Agent health...")
    try:
        response = requests.get(f"{base_url}/health", timeout=2)
        print(f"    Status: {response.json()['status']}")
        print(f"    Agent ID: {response.json()['agent_id']}")

        # Get agent card
        print("\n[+] Getting Agent Card...")
        response = requests.get(f"{base_url}/agent_card")
        card = response.json()
        print(f"    Name: {card['name']}")
        print(f"    Capabilities: {', '.join(card['capabilities'])}")

        print("\n[+] Note: Process video would require real YouTube URL")
        print("    Endpoint: POST /process_video")
        print("    Endpoint: POST /chat")
        print("    Endpoint: POST /extract_product")

    except requests.exceptions.RequestException:
        print("    ✗ YouTube Agent is not running (skip demo)")


def demo_product_agent():
    """Demonstrate Product Agent capabilities"""
    print_section("2. Product Agent Demo")

    # Product Agent is MCP-based, so we demonstrate via orchestrator
    print("\n[+] Product Agent is accessible via MCP")
    print("    Tools: search_products, get_product_details, recommend_by_features")


def demo_orchestrator():
    """Demonstrate Orchestrator capabilities"""
    print_section("3. Orchestrator Demo")

    from orchestrator.workflow import OrchestratorWorkflow

    orchestrator = OrchestratorWorkflow()

    # Demo 1: YouTube chat
    print("\n[+] Demo 1: YouTube Chat Query")
    print("    Query: 'What does this video say about headphones?'")
    result = orchestrator.run("What does this video say about headphones?")
    print(f"    Intent: {result['intent']}")
    print(f"    Response: {result['final_response'][:200]}...")

    # Demo 2: Product search
    print("\n[+] Demo 2: Product Search Query")
    print("    Query: 'Find me wireless headphones under $300'")
    result = orchestrator.run("Find me wireless headphones under $300")
    print(f"    Intent: {result['intent']}")
    products = result.get('product_response', {}).get('products', [])
    print(f"    Found {len(products)} products")
    if products:
        print(f"    Example: {products[0]['name']} - ${products[0]['price']}")

    # Demo 3: Combined
    print("\n[+] Demo 3: Combined Query")
    print("    Query: 'Show me similar products'")
    print("    YouTube URL: https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    result = orchestrator.run(
        "Show me similar products",
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    )
    print(f"    Intent: {result['intent']}")
    print(f"    Response preview: {result['final_response'][:300]}...")


def demo_agent_discovery():
    """Demonstrate agent discovery"""
    print_section("4. Agent Discovery Demo")

    from orchestrator.agent_registry import AgentRegistry

    registry = AgentRegistry()
    agents = registry.discover_agents()

    print(f"\n[+] Found {len(agents)} registered agents:")
    for agent in agents:
        print(f"\n    Agent: {agent.name}")
        print(f"    ID: {agent.agent_id}")
        print(f"    Capabilities: {', '.join(agent.capabilities)}")
        print(f"    Endpoint: {agent.endpoints.get('http', 'N/A')}")

    print(f"\n[+] All capabilities across agents:")
    capabilities = registry.list_all_capabilities()
    print(f"    {', '.join(capabilities)}")


def main():
    """Run full demonstration"""
    print("\n" + "="*60)
    print("  Federated Multi-Agent Product Discovery System")
    print("  Demonstration")
    print("="*60)

    try:
        # Check if services are running
        print("\n[+] Checking service availability...")

        demo_youtube_agent()
        demo_product_agent()

        print("\n[+] Running Orchestrator demos (no service dependencies)...")
        demo_agent_discovery()
        demo_orchestrator()

        print_section("Demonstration Complete")
        print("\nAll demonstrations finished successfully!")
        print("\nTo start all services, run:")
        print("  ./scripts/start_all.sh")

    except Exception as e:
        print(f"\n[!] Error during demonstration: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
