from typing import Optional
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel, BaseLLM
from langchain_community.llms import Ollama
from langchain_community.chat_models import ChatOllama
from langchain_community.embeddings import OllamaEmbeddings
from core.providers.base import BaseLLMProvider
from core.config import Config


class OllamaAdapter(BaseLLMProvider):
    """Ollama provider adapter"""

    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url

    def get_llm(self, model: Optional[str] = None, **kwargs) -> BaseLLM:
        return Ollama(
            base_url=self.base_url,
            model=model or Config.OLLAMA_MODEL,
            **kwargs
        )

    def get_chat_model(self, model: Optional[str] = None, **kwargs) -> BaseChatModel:
        return ChatOllama(
            base_url=self.base_url,
            model=model or Config.OLLAMA_MODEL,
            **kwargs
        )

    def get_embeddings(self, model: Optional[str] = None, **kwargs) -> Embeddings:
        return OllamaEmbeddings(
            base_url=self.base_url,
            model=model or "nomic-embed-text",  # Ollama embedding model (384 dim)
            **kwargs
        )

    def supports_structured_output(self) -> bool:
        return True
