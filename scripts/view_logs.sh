#!/bin/bash
# scripts/view_logs.sh - View service logs

echo "📋 Product Discovery System Logs"
echo "================================"
echo ""

# Check which logs exist
if [ -f "logs/orchestrator.log" ]; then
    echo "📄 Orchestrator Logs (last 50 lines):"
    echo "----------------------------------------"
    tail -n 50 logs/orchestrator.log
    echo ""
fi

if [ -f "logs/youtube_agent.log" ]; then
    echo "📄 YouTube Agent Logs (last 50 lines):"
    echo "----------------------------------------"
    tail -n 50 logs/youtube_agent.log
    echo ""
fi

if [ -f "logs/product_agent.log" ]; then
    echo "📄 Product Agent Logs (last 50 lines):"
    echo "----------------------------------------"
    tail -n 50 logs/product_agent.log
    echo ""
fi

if [ ! -f "logs/orchestrator.log" ] && [ ! -f "logs/youtube_agent.log" ] && [ ! -f "logs/product_agent.log" ]; then
    echo "No log files found yet. Logs are created when services are started."
    echo ""
    echo "To view logs in real-time, run:"
    echo "  tail -f logs/orchestrator.log"
    echo "  tail -f logs/youtube_agent.log"
fi
