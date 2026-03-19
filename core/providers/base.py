from abc import ABC, abstractmethod
from typing import Optional, List, Any
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel, BaseLLM


class BaseLLMProvider(ABC):
    """Base interface for LLM providers"""

    @abstractmethod
    def get_llm(self, model: Optional[str] = None, **kwargs) -> BaseLLM:
        """Get LLM instance for text generation"""
        pass

    @abstractmethod
    def get_chat_model(self, model: Optional[str] = None, **kwargs) -> BaseChatModel:
        """Get chat model instance"""
        pass

    @abstractmethod
    def get_embeddings(self, model: Optional[str] = None, **kwargs) -> Embeddings:
        """Get embeddings instance"""
        pass

    @abstractmethod
    def supports_structured_output(self) -> bool:
        """Check if provider supports structured output"""
        pass
