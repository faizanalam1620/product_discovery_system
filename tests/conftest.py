# tests/conftest.py
"""Pytest configuration and fixtures"""
import os
from dotenv import load_dotenv

# Load .env file but don't override environment variables set by pytest-env
# This allows other environment variables (like DATABASE_URL) to be loaded from .env
load_dotenv(override=False)
