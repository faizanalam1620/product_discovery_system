# agents/product_agent/error_handler.py
"""Error handler for product agent"""
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


class ProductAgentError(Exception):
    """Base error for product agent"""
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class ErrorHandler:
    """Handle errors in product agent"""

    @staticmethod
    def handle_api_error(e: Exception) -> Dict[str, Any]:
        """Handle API errors"""
        logger.error(f"API error: {str(e)}")
        return {
            "error": "api_error",
            "message": str(e),
            "products": [],
            "total": 0,
            "source": "error"
        }

    @staticmethod
    def handle_validation_error(e: Exception) -> Dict[str, Any]:
        """Handle validation errors"""
        logger.warning(f"Validation error: {str(e)}")
        return {
            "error": "validation_error",
            "message": str(e)
        }
