# Federated Multi-Agent Product Discovery System

A federated multi-agent system using LangGraph orchestration, agent cards for discovery, and MCP (Model Context Protocol) for inter-agent calls.

## Overview

This system enables users to:

- **Analyze YouTube product reviews** through RAG-based chat
- **Extract structured product information** from video transcripts
- **Discover similar products** via federated agent communication
- **Query product catalogs** with natural language

## Architecture

### Component Diagram

```mermaid
flowchart LR
    U[User in Streamlit UI] --> O[Orchestrator<br/>LangGraph + Router + Aggregator]
    O -->|A2A-style HTTP /invoke| Y[YouTube Agent]
    Y -->|Transcript + Embeddings| DB[(PostgreSQL + pgvector)]
    Y -->|MCP stdio tool calls| P[Product Agent]
    P -->|HTTP catalog calls| API[(FakeStore API / Mock)]
    O -->|Unified response| U
```

### Full Runtime Flows

#### 1) YouTube Chat Flow

```mermaid
sequenceDiagram
    participant UI as Streamlit UI
    participant O as Orchestrator
    participant Y as YouTube Agent
    participant DB as PostgreSQL+pgvector
    UI->>O: query + youtube_url
    O->>Y: /invoke(action=process_video)
    Y->>DB: upsert transcript + embeddings
    O->>Y: /invoke(action=chat)
    Y->>DB: retrieve relevant chunks
    Y-->>O: answer + sources
    O-->>UI: unified response
```

#### 2) Combined Similar-Products Flow (Agent-1 -> Agent-2 MCP)

```mermaid
sequenceDiagram
    participant UI as Streamlit UI
    participant O as Orchestrator
    participant Y as YouTube Agent
    participant P as Product Agent (MCP)
    participant API as FakeStore/Mock API
    UI->>O: query(similar/alternative) + youtube_url
    O->>Y: /invoke(action=similar_products)
    Y->>P: MCP plan_and_search_products(payload)
    P->>API: search_products (one or more calls)
    API-->>P: catalog products
    P-->>Y: structured JSON + plan
    Y-->>O: structured product + product list
    O-->>UI: unified response
```

#### 3) Product Search Flow

```mermaid
sequenceDiagram
    participant UI as Streamlit UI
    participant O as Orchestrator
    participant P as Product Agent (MCP)
    participant API as FakeStore/Mock API
    UI->>O: product-only query
    O->>P: MCP search_products
    P->>API: fetch + filter
    API-->>P: products
    P-->>O: structured JSON
    O-->>UI: unified response
```

### Requirement Coverage Snapshot

- **Implemented:** LangGraph orchestration, YouTube transcript + RAG chat, MCP Product Agent calls, structured product extraction, agent cards.
- **Implemented with caveats:** A2A-style `/invoke` envelope is implemented, while transport is hybrid (HTTP + MCP) for this POC.
- **Important limitation:** Current startup migration resets tables (`scripts/migrate_db.py`) and can clear previously processed embeddings on restart.
- **Protocol note:** Inter-agent delegation and payloads are structured, but this is not a strict external A2A SDK implementation.

### Components

- **YouTube Agent** - Processes videos, builds RAG pipeline, extracts product info
- **Product Agent** - Queries product catalogs via MCP, with HTTP A2A-style `/invoke` facade
- **Orchestrator** - Discovers agents, routes tasks, aggregates responses

## Technology Stack

| Component        | Technology                   |
| ---------------- | ---------------------------- |
| LLM Framework    | LangChain                    |
| Orchestration    | LangGraph                    |
| Agent Discovery  | Agent Cards                  |
| Inter-Agent Comm | MCP (Model Context Protocol) |
| Vector DB        | PostgreSQL + pgvector        |
| API Framework    | FastAPI                      |
| LLM Providers    | Bedrock, Zhipu/GLM, Ollama   |

---

## 🚀 Complete Setup Guide (For Beginners)

### Prerequisites

- **Python 3.10+** - Check with `python3 --version`
- **PostgreSQL 14+** - [Install guide](https://www.postgresql.org/download/)
- **pgvector extension** - For vector similarity search

### Step-by-Step Setup

```bash
# 1. Set up environment (creates venv, installs dependencies)
./scripts/setup.sh

# 2. Configure .env with your database URL and LLM provider
# Open .env and edit these values:
#    - LLM_PROVIDER (ollama, bedrock, or zhipu)
#    - DATABASE_URL (your PostgreSQL connection string)
nano .env

# 3. Start PostgreSQL
# macOS:      brew services start postgresql
# Linux:      sudo service postgresql start
# Windows:    Start PostgreSQL from Services

# 4. Create PostgreSQL database
createdb product_discovery

# 5. Run database migrations (creates tables and installs pgvector)
python scripts/migrate_db.py

# Note: this script recreates tables from scratch in current implementation.
# Use carefully if you need to preserve existing data.

# 6. Start services
./scripts/start_all.sh

# 7. Start Streamlit UI (in a new terminal)
./scripts/start_ui.sh
```

### Testing the System

Use the Streamlit UI for end-to-end testing:

```bash
# Install UI dependencies (first time only)
pip install -r ui/requirements.txt

# Start the UI (in a separate terminal)
./scripts/start_ui.sh

# Or run directly
streamlit run ui/streamlit_chat.py
```

Then open: **http://localhost:8501**

Features:

- 🎨 Beautiful gradient design
- 💬 Interactive chat interface
- 📹 YouTube URL input in sidebar
- 📦 Product cards with pricing
- 🔌 Real-time API status
- 💡 Example queries with one-click
- 🔁 Similar/alternative product flow from video context

Suggested test flow in UI:

1. Paste a YouTube review URL in the sidebar.
2. Ask: `Summarize this video in 5 points`.
3. Ask: `What product is reviewed here? Give structured details`.
4. Ask: `Show me similar products like this`.

### Stopping Services

When done, press `Ctrl+C` in the terminal running `start_all.sh`, or run:

```bash
# Find and kill the processes
ps aux | grep "python -m agents" | awk '{print $2}' | xargs kill
ps aux | grep "python -m orchestrator" | awk '{print $2}' | xargs kill
```

---

## Quick Start (Experienced Users)

### Installation

```bash
# Run setup script
./scripts/setup.sh

# Edit environment configuration
nano .env
```

### Environment Configuration

```env
# LLM Provider (ollama, bedrock, zhipu)
LLM_PROVIDER=ollama

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/product_discovery

# Service Ports
YOUTUBE_AGENT_PORT=18001
PRODUCT_AGENT_PORT=8002
ORCHESTRATOR_PORT=8000

# Provider-specific settings (see .env.example)
```

### Running Services

```bash
# Start all services
./scripts/start_all.sh
```

### Using the System

Primary path (recommended): **Streamlit UI**

1. Start services: `./scripts/start_all.sh`
2. Start UI: `./scripts/start_ui.sh`
3. Open `http://localhost:8501`
4. Paste YouTube URL in sidebar
5. Try:
   - `Summarize this video in 5 points`
   - `What product is reviewed here? Give structured details`
   - `Show me similar products like this`
   - `Show me alternatives under $100 from this video context`

Optional (programmatic): you can still use `python -m orchestrator.main` or direct APIs.

## Services

### YouTube Agent (port 18001)

Endpoints:

- `GET /health` - Health check
- `GET /agent_card` - Agent metadata
- `POST /process_video` - Process video and create embeddings
- `POST /chat` - RAG-based chat with video content
- `POST /extract_product` - Extract structured product info

### Product Agent (MCP Server)

Available MCP Tools:

- `search_products` - Search product catalog with filters
- `get_product_details` - Get detailed product info
- `recommend_by_features` - Get recommendations by features
- `plan_and_search_products` - LLM-assisted plan + multi-step product retrieval

HTTP facade (A2A-style):

- `GET /health`
- `GET /agent_card`
- `POST /invoke`

### Orchestrator (port 8000)

Routes user queries to appropriate agents:

- YouTube Chat queries → YouTube Agent
- Product Search queries → Product Agent
- Combined queries → Both agents (aggregated)

## Database Schema

### PostgreSQL + pgvector

- `videos` - YouTube video metadata
- `transcripts` - Video transcript content
- `video_embeddings` - Vector embeddings for RAG

## Development

### Running Tests

```bash
# Unit tests (test individual components)
pytest tests/unit/

# Integration tests (test services together)
pytest tests/integration/

# All tests with verbose output
pytest tests/ -v

# Run specific test
pytest tests/unit/test_agent_registry.py -v
```

### Test Coverage

| Test File                     | What It Tests                                   |
| ----------------------------- | ----------------------------------------------- |
| `test_agent_registry.py`    | Agent discovery and registration                |
| `test_llm_factory.py`       | LLM provider switching (Bedrock, Zhipu, Ollama) |
| `test_video_processor.py`   | YouTube transcript extraction                   |
| `test_rag_pipeline.py`      | RAG query and retrieval                         |
| `test_product_extractor.py` | Product info extraction                         |
| `test_embedding_service.py` | Vector embedding creation                       |
| `test_router.py`            | Query routing logic                             |
| `test_youtube_agent.py`     | YouTube Agent integration                       |
| `test_product_agent.py`     | Product Agent integration                       |
| `test_orchestrator.py`      | Orchestrator workflow                           |
| `test_db.py`                | Database operations                             |

### Project Structure

```
product_discovery_system/
├── agents/
│   ├── youtube_agent/      # YouTube review processing
│   └── product_agent/      # Product catalog queries
├── orchestrator/            # Multi-agent coordination
├── core/                   # LLM provider abstraction
├── db/                     # Database models & migrations
├── tests/                  # Unit & integration tests
├── scripts/                # Setup & start scripts
└── docs/                   # Design & implementation docs
```

## Documentation

- [Design Document](docs/plans/2025-03-18-federated-multi-agent-product-discovery-system-design.md)
- [Implementation Plan](docs/plans/2025-03-18-product-discovery-system-implementation.md)

---

## 📋 Quick Reference

### Services & Ports

| Service       | Port | Access Method     |
| ------------- | ---- | ----------------- |
| YouTube Agent | 18001 | Internal API      |
| Product Agent | 8002 | Internal API      |
| Orchestrator  | 8000 | API / Streamlit   |
| Product MCP   | -    | MCP (stdio)       |
| Streamlit UI  | 8501 | Web Interface     |

### API Endpoints (YouTube Agent)

```
GET    /health           - Health check
GET    /agent_card       - Agent metadata
POST   /process_video    - Process YouTube video
POST   /chat             - RAG-based chat
POST   /extract_product  - Extract product info
```

### Common Commands

```bash
# Setup
./scripts/setup.sh

# Start all services (APIs)
./scripts/start_all.sh

# Start Streamlit UI (separate terminal)
./scripts/start_ui.sh

# View service logs
./scripts/view_logs.sh

# View logs in real-time
tail -f logs/orchestrator.log
tail -f logs/youtube_agent.log

# Run tests
pytest tests/

# Database migration
python scripts/migrate_db.py

# Note: this script currently recreates tables (destructive reset).
```

### Testing URLs

- **Streamlit UI:** `http://localhost:8501` (Beautiful chatbot - Recommended!)

### Troubleshooting

**Issue:** PostgreSQL connection failed

```bash
# Start PostgreSQL
brew services start postgresql  # macOS
sudo service postgresql start   # Linux
```

**Issue:** pgvector extension not found

```bash
psql -d product_discovery -c "CREATE EXTENSION vector;"
```

**Issue:** Module not found

```bash
# Ensure virtual environment is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r agents/youtube_agent/requirements.txt
pip install -r orchestrator/requirements.txt
```

**Issue:** Ollama model not available

```bash
# Pull the model
ollama pull llama3.2
```

**Issue:** Getting 500 errors in UI

```bash
# View detailed logs
./scripts/view_logs.sh

# Or watch logs in real-time
tail -f logs/orchestrator.log
tail -f logs/youtube_agent.log
```

**Logs Location:**
- `logs/orchestrator.log` - Orchestrator logs
- `logs/youtube_agent.log` - YouTube Agent logs
- `logs/product_agent.log` - Product Agent logs (if applicable)

## License

MIT License
