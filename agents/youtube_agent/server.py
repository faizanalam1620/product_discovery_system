# agents/youtube_agent/server.py
"""FastAPI-based A2A server for YouTube Product Review Agent"""
import logging
import traceback
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from agents.youtube_agent.video_processor import VideoProcessor
from agents.youtube_agent.embedding_service import EmbeddingService
from agents.youtube_agent.rag_pipeline import RAGPipeline
from agents.youtube_agent.product_extractor import ProductExtractor
from orchestrator.agent_registry import AgentRegistry
from orchestrator.mcp_client import plan_and_search_products
from db.connection import get_session
from db.models import Transcript, Video
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/youtube_agent.log')
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI(title="YouTube Product Review Agent")

# Initialize services
try:
    video_processor = VideoProcessor()
    embedding_service = EmbeddingService()
    product_extractor = ProductExtractor()
    product_mcp_command = "python"
    product_mcp_args = ["-m", "agents.product_agent.mcp_server"]
    try:
        registry = AgentRegistry()
        registry.discover_agents()
        product_agent = registry.get_agent("product-discovery-agent")
        if product_agent and product_agent.mcp_config:
            product_mcp_command = product_agent.mcp_config.get("command", product_mcp_command)
            product_mcp_args = product_agent.mcp_config.get("args", product_mcp_args)
    except Exception as registry_error:
        logger.warning("Failed to resolve Product Agent MCP config from registry: %s", str(registry_error))
    logger.info("YouTube Agent services initialized successfully")
except Exception as e:
    logger.error(f"Error initializing services: {str(e)}")
    logger.error(f"Traceback: {traceback.format_exc()}")
    raise


class ProcessVideoRequest(BaseModel):
    url: str


class ChatRequest(BaseModel):
    video_id: str
    question: str


class ExtractProductRequest(BaseModel):
    video_id: str


class ChatResponse(BaseModel):
    answer: str
    sources: List[str]


class ProductInfo(BaseModel):
    name: str
    category: str
    features: List[str]
    price: Optional[float]
    brand: Optional[str]


class ProcessVideoResponse(BaseModel):
    video_id: str
    title: Optional[str]
    status: str
    message: str


class SimilarProductsRequest(BaseModel):
    video_id: str
    query: str
    max_results: int = 5


class A2AInvokeRequest(BaseModel):
    from_agent: str = "orchestrator"
    to_agent: str = "youtube-review-agent"
    action: str
    payload: dict


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "agent_id": "youtube-review-agent"}


@app.get("/agent_card")
async def get_agent_card():
    """Get agent card"""
    with open("agents/youtube_agent/agent_card.json", "r") as f:
        return json.load(f)


@app.post("/process_video", response_model=ProcessVideoResponse)
async def process_video(request: ProcessVideoRequest):
    """Process a YouTube video - extract transcript and create embeddings"""
    logger.info(f"Processing video: {request.url}")
    try:
        # Extract video ID
        video_id = video_processor.extract_video_id(request.url)
        if not video_id:
            logger.error(f"Invalid YouTube URL: {request.url}")
            raise HTTPException(status_code=400, detail="Invalid YouTube URL")

        logger.info(f"Video ID extracted: {video_id}")

        # Check if video already processed
        existing_video = embedding_service.check_video_exists(video_id)
        if existing_video:
            if embedding_service.has_embeddings(existing_video.id):
                logger.info(f"Video {video_id} already processed")
                return ProcessVideoResponse(
                    video_id=video_id,
                    title=existing_video.title if existing_video.title else f"Video {video_id}",
                    status="already_processed",
                    message="Video already processed and ready for queries"
                )
            logger.warning(
                "Video %s exists but has no embeddings. Reprocessing transcript and embeddings.",
                video_id,
            )

        # Fetch transcript
        logger.info(f"Fetching transcript for video {video_id}")
        transcript = video_processor.get_transcript(request.url)
        logger.info(f"Transcript fetched: {len(transcript)} characters")

        # Create video record
        logger.info("Creating video record...")
        video_info = video_processor.get_video_info(request.url)
        if existing_video:
            video = existing_video
            logger.info(f"Using existing video record with ID: {video.id}")
        else:
            video = embedding_service.create_video_record(
                video_id=video_id,
                title=video_info.get("title"),
                channel_name=video_info.get("channel_name"),
                url=request.url
            )
            logger.info(f"Video record created with ID: {video.id}")

        # Embed and store
        logger.info("Creating embeddings...")
        embedding_service.embed_and_store(video.id, transcript)
        logger.info("Embeddings created and stored successfully")

        return ProcessVideoResponse(
            video_id=video_id,
            title=video.title,
            status="processed",
            message="Video processed successfully"
        )

    except ValueError as e:
        logger.error(f"Validation error: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing video: {str(e)}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.post("/chat", response_model=ChatResponse)
async def chat_with_video(request: ChatRequest):
    """Chat with video content using RAG"""
    try:
        # Get video from database
        video = embedding_service.check_video_exists(request.video_id)
        if not video:
            raise HTTPException(status_code=404, detail="Video not found. Process it first.")

        # Create RAG pipeline and query
        rag = RAGPipeline(video.id)
        answer = rag.query(request.question)

        # Get relevant chunks as sources
        chunks = rag.retrieve(request.question, top_k=3)
        sources = [chunk["text"][:100] + "..." for chunk in chunks]

        return ChatResponse(answer=answer, sources=sources)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.post("/extract_product", response_model=ProductInfo)
async def extract_product(request: ExtractProductRequest):
    """Extract product information from video"""
    try:
        video = embedding_service.check_video_exists(request.video_id)
        if not video:
            raise HTTPException(status_code=404, detail="Video not found. Process it first.")

        # Get transcript from database
        session = get_session()
        try:
            transcript = session.query(Transcript).filter(
                Transcript.video_id == video.id
            ).first()
            if not transcript:
                raise HTTPException(status_code=404, detail="Transcript not found")
        finally:
            session.close()

        # Extract product info
        product = product_extractor.extract(transcript.content)

        return ProductInfo(**product)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.post("/similar_products")
async def similar_products(request: SimilarProductsRequest):
    """Direct Agent-1 -> Agent-2 MCP delegation for similar product discovery."""
    try:
        video = embedding_service.check_video_exists(request.video_id)
        if not video:
            raise HTTPException(status_code=404, detail="Video not found. Process it first.")

        max_results = max(1, min(request.max_results, 20))

        session = get_session()
        try:
            transcript = session.query(Transcript).filter(
                Transcript.video_id == video.id
            ).first()
            if not transcript:
                raise HTTPException(status_code=404, detail="Transcript not found")
        finally:
            session.close()

        product = product_extractor.extract(transcript.content)
        delegation_meta = {
            "from_agent": "youtube-review-agent",
            "to_agent": "product-discovery-agent",
            "mode": "mcp",
            "intent": "similar_products",
            "video_id": request.video_id,
        }

        product_response = await plan_and_search_products(
            user_query=request.query,
            product_context=product,
            transcript_context=transcript.content[:6000],
            max_results=max_results,
            delegation_meta=delegation_meta,
            command=product_mcp_command,
            args=product_mcp_args,
        )

        return {
            "video_id": request.video_id,
            "product": product,
            "products": product_response.get("products", []),
            "total": product_response.get("total", 0),
            "source": product_response.get("source", "none"),
            "plan": product_response.get("plan", {}),
            "delegation": product_response.get("delegation", delegation_meta),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.post("/invoke")
async def invoke(request: A2AInvokeRequest):
    """A2A-style invoke endpoint for YouTube Agent capabilities."""
    action = request.action
    payload = request.payload or {}

    if action == "process_video":
        return (await process_video(ProcessVideoRequest(**payload))).model_dump()
    if action == "chat":
        return (await chat_with_video(ChatRequest(**payload))).model_dump()
    if action == "extract_product":
        return (await extract_product(ExtractProductRequest(**payload))).model_dump()
    if action == "similar_products":
        return await similar_products(SimilarProductsRequest(**payload))

    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")


if __name__ == "__main__":
    import uvicorn
    from core.config import Config

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=Config.YOUTUBE_AGENT_PORT
    )
