import pytest
from core.llm_factory import get_llm, get_chat_model, get_embeddings, LLMProvider, _get_provider
from core.providers.ollama_adapter import OllamaAdapter
from core.providers.bedrock_adapter import BedrockAdapter
from core.providers.zhipu_adapter import ZhipuAdapter
from dotenv import load_dotenv
import os

# Load .env but don't override existing environment variables (important for pytest conftest)
load_dotenv(override=False)

# Save original LLM_PROVIDER value
ORIGINAL_LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "ollama")


@pytest.fixture(autouse=True)
def reset_llm_provider():
    """Reset LLM provider to original value after each test"""
    yield
    # Restore original LLM_PROVIDER
    os.environ["LLM_PROVIDER"] = ORIGINAL_LLM_PROVIDER
    # Clear providers cache
    _get_provider.__globals__["_providers"].clear()



def test_get_llm_with_ollama():
    """Test getting LLM instance with Ollama provider"""
    os.environ["LLM_PROVIDER"] = "ollama"
    os.environ["OLLAMA_MODEL"] = "llama3.2"

    llm = get_llm()
    assert llm is not None
    # Verify it's an Ollama LLM by checking the class name
    assert "Ollama" in str(type(llm).__name__)


def test_get_chat_model_with_ollama():
    """Test getting chat model instance with Ollama provider"""
    os.environ["LLM_PROVIDER"] = "ollama"

    chat_model = get_chat_model()
    assert chat_model is not None
    assert "ChatOllama" in str(type(chat_model).__name__)


def test_get_embeddings_with_ollama():
    """Test getting embeddings instance with Ollama provider"""
    os.environ["LLM_PROVIDER"] = "ollama"

    embeddings = get_embeddings()
    assert embeddings is not None
    assert "OllamaEmbeddings" in str(type(embeddings).__name__)


def test_provider_ollama_adapter():
    """Test Ollama adapter directly"""
    os.environ["LLM_PROVIDER"] = "ollama"
    os.environ["OLLAMA_BASE_URL"] = "http://localhost:11434"

    provider = _get_provider()
    assert isinstance(provider, OllamaAdapter)
    assert provider.supports_structured_output()


def test_provider_bedrock_adapter():
    """Test Bedrock adapter directly"""
    os.environ["LLM_PROVIDER"] = "bedrock"
    os.environ["AWS_REGION"] = "us-east-1"

    provider = _get_provider()
    assert isinstance(provider, BedrockAdapter)
    assert provider.supports_structured_output()


def test_provider_zhipu_adapter():
    """Test Zhipu adapter directly"""
    os.environ["LLM_PROVIDER"] = "zhipu"
    os.environ["ZHIPU_API_KEY"] = "test_key_12345"

    provider = _get_provider()
    assert isinstance(provider, ZhipuAdapter)
    assert provider.supports_structured_output()


def test_zhipu_requires_api_key():
    """Test that Zhipu provider requires API key"""
    os.environ["LLM_PROVIDER"] = "zhipu"
    if "ZHIPU_API_KEY" in os.environ:
        del os.environ["ZHIPU_API_KEY"]

    # Clear cached providers to force re-initialization
    import core.llm_factory as factory
    factory._providers.clear()

    with pytest.raises(ValueError, match="ZHIPU_API_KEY environment variable required"):
        _get_provider()


def test_get_llm_fallback():
    """Test fallback provider if primary fails"""
    # This test will verify fallback logic later
    pass


@pytest.mark.skipif(
    os.environ.get("SKIP_LLM_TESTS", "true").lower() == "true",
    reason="LLM service not available, set SKIP_LLM_TESTS=false to enable"
)
def test_llm_generate():
    """Test basic text generation"""
    llm = get_llm()
    response = llm.invoke("Say 'Hello'")
    assert "Hello" in str(response) or "hello" in str(response)
