#!/bin/bash
# scripts/start_ui.sh - Start Streamlit UI

set -e

echo "Starting Product Discovery System UI..."
echo "===================================="

# Activate virtual environment if exists
if [ -d "venv" ]; then
    echo "Activating virtual environment..."
    source venv/bin/activate
fi

# Check if Streamlit is installed
if ! python -c "import streamlit" 2>/dev/null; then
    echo "Streamlit not found. Installing..."
    pip install -r ui/requirements.txt
fi

# Check if services are running
echo "Checking if services are running..."
if ! curl -s http://localhost:18001/health > /dev/null 2>&1; then
    echo "⚠️  Warning: YouTube Agent is not running (http://localhost:18001)"
    echo "   Start it with: ./scripts/start_all.sh"
fi

if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "⚠️  Warning: Orchestrator is not running (http://localhost:8000)"
    echo "   Start it with: ./scripts/start_all.sh"
fi

if ! curl -s http://localhost:8002/health > /dev/null 2>&1; then
    echo "⚠️  Warning: Product Agent is not running (http://localhost:8002)"
    echo "   Start it with: ./scripts/start_all.sh"
fi

echo ""
echo "Starting Streamlit UI..."
echo "UI will be available at: http://localhost:8501"
echo ""
echo "Press Ctrl+C to stop"
echo ""

# Start Streamlit
streamlit run ui/streamlit_chat.py --server.port 8501 --server.address 0.0.0.0
