# orchestrator/main.py
"""Main entry point for Orchestrator"""
import argparse
from orchestrator.workflow import OrchestratorWorkflow


def main():
    parser = argparse.ArgumentParser(description="Product Discovery Orchestrator")
    parser.add_argument("query", help="User query")
    parser.add_argument("--youtube-url", help="YouTube video URL")

    args = parser.parse_args()

    orchestrator = OrchestratorWorkflow()
    result = orchestrator.run(args.query, args.youtube_url)

    print("\n=== Orchestrator Response ===\n")
    print(result.get("final_response", "No response"))
    print("\n=============================\n")


if __name__ == "__main__":
    main()
