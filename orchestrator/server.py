# orchestrator/server.py
"""FastAPI server for Orchestrator"""
import logging
import traceback
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from orchestrator.workflow import OrchestratorWorkflow

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('logs/orchestrator.log')
    ]
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Orchestrator API")

# Initialize orchestrator
orchestrator = OrchestratorWorkflow()
logger.info("Orchestrator initialized")


class ChatRequest(BaseModel):
    """Chat request model"""
    query: str
    youtube_url: Optional[str] = None


class ChatResponse(BaseModel):
    """Chat response model"""
    response: str
    intent: Optional[str] = None
    video_id: Optional[str] = None
    products: Optional[list] = None


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    logger.info("Health check requested")
    return {"status": "healthy", "service": "orchestrator"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Process user query through the orchestrator

    - **query**: User's question or request
    - **youtube_url**: Optional YouTube video URL
    """
    try:
        logger.info(f"Received chat request - Query: '{request.query}', YouTube URL: {request.youtube_url}")

        result = orchestrator.run(request.query, request.youtube_url)

        logger.info(f"Orchestrator result: intent={result.get('intent')}, video_id={result.get('video_id')}, final_response={result.get('final_response')}")

        # Safely extract products (handle None case)
        product_response = result.get("product_response")
        products = product_response.get("products") if product_response else None

        chat_response = ChatResponse(
            response=result.get("final_response", "No response generated"),
            intent=result.get("intent"),
            video_id=result.get("video_id"),
            products=products
        )

        logger.info(f"Returning ChatResponse: {chat_response.model_dump_json()}")
        return chat_response

    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Error processing request: {str(e)}\n{traceback.format_exc()}")


if __name__ == "__main__":
    import uvicorn
    from core.config import Config

    logger.info(f"Starting Orchestrator server on port {Config.ORCHESTRATOR_PORT}")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=Config.ORCHESTRATOR_PORT,
        log_level="info"
    )
