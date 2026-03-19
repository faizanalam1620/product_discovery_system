#!/bin/bash
# scripts/demo.sh - Run demonstration

set -e

echo "Running Product Discovery System Demo..."
echo "========================================"

# Activate virtual environment if exists
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Run demo
python tests/demo.py

echo ""
echo "========================================"
echo "Demo completed!"
