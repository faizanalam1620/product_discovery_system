from typing import Optional
import boto3
from langchain_aws import ChatBedrock, BedrockEmbeddings
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel, BaseLLM
from core.providers.base import BaseLLMProvider
from core.config import Config


class BedrockAdapter(BaseLLMProvider):
    """AWS Bedrock provider adapter"""

    def __init__(self, region_name: str = "us-east-1"):
        self.region = region_name
        self.client = boto3.client("bedrock-runtime", region_name=region_name)

    def get_llm(self, model: Optional[str] = None, **kwargs) -> BaseLLM:
        return self.get_chat_model(model, **kwargs)

    def get_chat_model(self, model: Optional[str] = None, **kwargs) -> BaseChatModel:
        return ChatBedrock(
            model_id=model or Config.BEDROCK_MODEL_ID,
            region_name=self.region,
            **kwargs
        )

    def get_embeddings(self, model: Optional[str] = None, **kwargs) -> Embeddings:
        return BedrockEmbeddings(
            model_id=model or "amazon.titan-embed-text-v2:0",  # Bedrock embedding model (1536 dim)
            region_name=self.region,
            **kwargs
        )

    def supports_structured_output(self) -> bool:
        return True
