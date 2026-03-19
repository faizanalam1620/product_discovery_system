#!/bin/bash
# scripts/start_all.sh - Start all services

set -e

echo "Starting Product Discovery System Services..."
echo "=============================================="

# Activate virtual environment if exists
if [ -d "venv" ]; then
    echo "Activating virtual environment..."
    source venv/bin/activate
fi

# Check if PostgreSQL is running
echo "Checking PostgreSQL..."
if ! pg_isready -q 2>/dev/null; then
    echo "Error: PostgreSQL is not running. Please start PostgreSQL first."
    echo "Example: brew services start postgresql (macOS)"
    exit 1
fi

echo "✓ PostgreSQL is running"

# Run database migrations (Python-based, no Alembic)
echo "Running database migrations..."
python scripts/migrate_db.py
echo "✓ Database migrations completed"

# Start YouTube Agent
# Set YouTube Agent port to avoid VPN tunnel conflicts
export YOUTUBE_AGENT_PORT=18001
echo "Starting YouTube Agent (port $YOUTUBE_AGENT_PORT)..."
python -m agents.youtube_agent.main &
YOUTUBE_PID=$!
echo "✓ YouTube Agent started (PID: $YOUTUBE_PID) on port $YOUTUBE_AGENT_PORT"

# Wait for YouTube Agent to be ready
sleep 2

# Start Product Agent HTTP facade (MCP still used internally for tool transport)
echo "Starting Product Agent (port 8002)..."
python -m agents.product_agent.main &
PRODUCT_PID=$!
echo "✓ Product Agent started (PID: $PRODUCT_PID)"

# Wait for Product Agent to be ready
sleep 1

# Start Orchestrator
echo "Starting Orchestrator (port 8000)..."
python -m orchestrator.server &
ORCHESTRATOR_PID=$!
echo "✓ Orchestrator started (PID: $ORCHESTRATOR_PID)"

echo ""
echo "=============================================="
echo "All services started!"
echo ""
echo "Services:"
echo "  - YouTube Agent: http://localhost:$YOUTUBE_AGENT_PORT"
echo "  - Product Agent: http://localhost:8002"
echo "  - Orchestrator: http://localhost:8000"
echo "  - Product MCP: stdio (invoked by YouTube/Orchestrator)"
echo ""
echo "To stop services, press Ctrl+C or kill processes:"
echo "  kill $YOUTUBE_PID $PRODUCT_PID $ORCHESTRATOR_PID"
echo ""
echo "To test via Streamlit UI:"
echo "  ./scripts/start_ui.sh"
echo ""

# Keep script running
trap "echo 'Stopping services...'; kill $YOUTUBE_PID $PRODUCT_PID $ORCHESTRATOR_PID 2>/dev/null; exit 0" INT TERM

wait
