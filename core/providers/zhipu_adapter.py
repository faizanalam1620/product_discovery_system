from typing import Optional
import os
from core.providers.base import BaseLLMProvider
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel, BaseLLM
from langchain_openai import ChatOpenAI
from langchain_openai import OpenAIEmbeddings
from core.config import Config


class ZhipuAdapter(BaseLLMProvider):
    """Zhipu AI (GLM) provider adapter with custom API base support"""

    def __init__(self, api_key: str, api_base: Optional[str] = None):
        self.api_key = api_key
        self.api_base = api_base or os.getenv("ZHIPU_API_BASE", "https://api.z.ai/api/coding/paas/v4")

    def get_llm(self, model: Optional[str] = None, **kwargs) -> BaseLLM:
        return self.get_chat_model(model, **kwargs)

    def get_chat_model(self, model: Optional[str] = None, **kwargs) -> BaseChatModel:
        """Get chat model using OpenAI-compatible interface"""
        return ChatOpenAI(
            api_key=self.api_key,
            base_url=self.api_base,
            model=model or Config.ZHIPU_MODEL,
            **kwargs
        )

    def get_embeddings(self, model: Optional[str] = None, **kwargs) -> Embeddings:
        """Get embeddings using OpenAI-compatible interface"""
        return OpenAIEmbeddings(
            api_key=self.api_key,
            base_url=self.api_base,
            model=model or "embedding-2",  # Zhipu embedding model (1024 dim)
            **kwargs
        )

    def supports_structured_output(self) -> bool:
        return True
