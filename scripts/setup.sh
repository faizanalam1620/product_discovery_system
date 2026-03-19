#!/bin/bash
# scripts/setup.sh - Setup development environment

set -e

echo "Setting up Product Discovery System..."
echo "======================================="

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install Python dependencies
echo "Installing dependencies..."

# Core dependencies
pip install --upgrade pip
pip install fastapi uvicorn langchain langchain-community langchain-openai \
    langchain-postgres langchain-aws langgraph sqlalchemy alembic pydantic \
    youtube-transcript-api httpx python-dotenv boto3 anthropic psycopg2-binary

# Install additional requirements
if [ -f "agents/youtube_agent/requirements.txt" ]; then
    pip install -r agents/youtube_agent/requirements.txt
fi

if [ -f "agents/product_agent/requirements.txt" ]; then
    pip install -r agents/product_agent/requirements.txt
fi

if [ -f "orchestrator/requirements.txt" ]; then
    pip install -r orchestrator/requirements.txt
fi

if [ -f "ui/requirements.txt" ]; then
    pip install -r ui/requirements.txt
fi

echo "✓ Dependencies installed"

# Create .env file if not exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ Created .env file (please edit with your configuration)"
else
    echo "✓ .env file already exists"
fi

# Create logs directory
mkdir -p logs
echo "✓ Created logs directory"

# Initialize git repo if not exists
if [ ! -d ".git" ]; then
    echo "Initializing git repository..."
    git init
    echo "✓ Git repository initialized"
fi

echo ""
echo "======================================="
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "  1. Edit .env with your configuration"
echo "  2. Create PostgreSQL database: createdb product_discovery"
echo "  3. Run database migrations: python scripts/migrate_db.py"
echo "  4. Start services: ./scripts/start_all.sh"
echo "  5. Run demo: python tests/demo.py"
echo ""
