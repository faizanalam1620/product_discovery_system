import os
import logging
from typing import Optional
from dotenv import load_dotenv
from core.providers.bedrock_adapter import BedrockAdapter
from core.providers.zhipu_adapter import ZhipuAdapter
from core.providers.ollama_adapter import OllamaAdapter
from core.providers.base import BaseLLMProvider
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel, BaseLLM

logger = logging.getLogger(__name__)

# Load .env file but don't override existing environment variables
# This allows tests to set LLM_PROVIDER before this module is imported
load_dotenv(override=False)


class LLMProvider:
    OLLAMA = "ollama"
    BEDROCK = "bedrock"
    ZHIPU = "zhipu"


_providers: dict[str, BaseLLMProvider] = {}


def _get_provider() -> BaseLLMProvider:
    """Get or create provider instance based on environment"""
    provider_type = os.getenv("LLM_PROVIDER", LLMProvider.OLLAMA).lower()

    if provider_type in _providers:
        return _providers[provider_type]

    if provider_type == LLMProvider.BEDROCK:
        provider = BedrockAdapter(region_name=os.getenv("AWS_REGION", "us-east-1"))
    elif provider_type == LLMProvider.ZHIPU:
        api_key = os.getenv("ZHIPU_API_KEY")
        api_base = os.getenv("ZHIPU_API_BASE")
        if not api_key:
            raise ValueError("ZHIPU_API_KEY environment variable required for Zhipu provider")
        provider = ZhipuAdapter(api_key=api_key, api_base=api_base)
    else:  # Default to Ollama
        provider = OllamaAdapter(base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))

    _providers[provider_type] = provider
    return provider


def get_llm(**kwargs) -> BaseLLM:
    """Get LLM instance for text generation"""
    return _get_provider().get_llm(**kwargs)


def get_chat_model(**kwargs) -> BaseChatModel:
    """Get chat model instance"""
    return _get_provider().get_chat_model(**kwargs)


def get_embeddings(**kwargs) -> Embeddings:
    """Get embeddings instance

    If EMBEDDING_PROVIDER is set in Config, use that provider for embeddings.
    Otherwise, use the same provider as the LLM.
    """
    from core.config import Config

    # Check if a separate embedding provider is configured
    if Config.EMBEDDING_PROVIDER:
        embedding_provider_type = Config.EMBEDDING_PROVIDER.lower()
        logger.info(f"Using separate embedding provider: {embedding_provider_type}")

        if embedding_provider_type == LLMProvider.OLLAMA:
            provider = OllamaAdapter(base_url=Config.OLLAMA_BASE_URL)
        elif embedding_provider_type == LLMProvider.BEDROCK:
            provider = BedrockAdapter(region_name=Config.AWS_REGION)
        elif embedding_provider_type == LLMProvider.ZHIPU:
            provider = ZhipuAdapter(
                api_key=Config.ZHIPU_API_KEY,
                api_base=Config.ZHIPU_API_BASE
            )
        else:
            # Default to Ollama for embeddings if invalid provider
            provider = OllamaAdapter(base_url=Config.OLLAMA_BASE_URL)

        return provider.get_embeddings(**kwargs)
    else:
        # Use the same provider as the LLM
        return _get_provider().get_embeddings(**kwargs)
