import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration"""

    # LLM
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama")
    AWS_REGION: str = os.getenv("AWS_REGION", "us-east-1")
    BEDROCK_MODEL_ID: str = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022")
    ZHIPU_API_KEY: Optional[str] = os.getenv("ZHIPU_API_KEY")
    ZHIPU_MODEL: str = os.getenv("ZHIPU_MODEL", "glm-4")
    ZHIPU_API_BASE: Optional[str] = os.getenv("ZHIPU_API_BASE")
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2")

    # Embedding - Provider-specific defaults
    # Ollama (default): nomic-embed-text (768 dim)
    # Bedrock: amazon.titan-embed-text-v2:0 (1536 dim)
    # Zhipu: embedding-2 (1024 dim)

    # Allow separate embedding provider (e.g., use Ollama for embeddings, Zhipu for LLM)
    EMBEDDING_PROVIDER: Optional[str] = os.getenv("EMBEDDING_PROVIDER")

    # Default embedding model (for Ollama as default LLM)
    DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"

    # Allow explicit EMBEDDING_MODEL override for any provider
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)

    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/product_discovery")

    # Services
    YOUTUBE_AGENT_PORT: int = int(os.getenv("YOUTUBE_AGENT_PORT", "18001"))
    PRODUCT_AGENT_PORT: int = int(os.getenv("PRODUCT_AGENT_PORT", "8002"))
    ORCHESTRATOR_PORT: int = int(os.getenv("ORCHESTRATOR_PORT", "8000"))

    # YouTube
    TRANSCRIPT_RETRY_ATTEMPTS: int = 3
    TRANSCRIPT_LANGUAGES: list[str] = []  # Empty = accept any available language, None = first available

    # Embedding
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
