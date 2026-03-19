# tests/unit/test_video_processor.py
"""Unit tests for video processor"""
import pytest
from agents.youtube_agent.video_processor import VideoProcessor
from core.config import Config


def test_extract_video_id():
    """Test extracting video ID from YouTube URL"""
    processor = VideoProcessor()
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    video_id = processor.extract_video_id(url)
    assert video_id == "dQw4w9WgXcQ"


def test_extract_video_id_short():
    """Test extracting video ID from short YouTube URL"""
    processor = VideoProcessor()
    url = "https://youtu.be/dQw4w9WgXcQ"
    video_id = processor.extract_video_id(url)
    assert video_id == "dQw4w9WgXcQ"


def test_extract_video_id_invalid():
    """Test extracting video ID from invalid URL"""
    processor = VideoProcessor()
    url = "https://example.com/not-youtube"
    video_id = processor.extract_video_id(url)
    assert video_id is None


def test_get_video_info():
    """Test getting basic video information"""
    processor = VideoProcessor()
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    info = processor.get_video_info(url)
    assert info["video_id"] == "dQw4w9WgXcQ"
    assert info["url"] == url


def test_get_transcript_surfaces_empty_xml_error(monkeypatch):
    """Map XML parse failures to a clear transcript fetch error"""
    processor = VideoProcessor()
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    monkeypatch.setattr(Config, "TRANSCRIPT_RETRY_ATTEMPTS", 1)
    monkeypatch.setattr(Config, "TRANSCRIPT_LANGUAGES", ["en"])

    def _raise_parse_error(video_id, languages):
        raise RuntimeError("no element found: line 1, column 0")

    monkeypatch.setattr(processor, "_fetch_with_fallbacks", _raise_parse_error)

    with pytest.raises(ValueError, match="empty transcript payload"):
        processor.get_transcript(url)


def test_get_transcript_returns_text(monkeypatch):
    """Combine transcript chunks into a single string"""
    processor = VideoProcessor()
    url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    monkeypatch.setattr(Config, "TRANSCRIPT_RETRY_ATTEMPTS", 1)
    monkeypatch.setattr(Config, "TRANSCRIPT_LANGUAGES", ["en"])

    def _mock_fetch(video_id, languages):
        return "hello world"

    monkeypatch.setattr(processor, "_fetch_with_fallbacks", _mock_fetch)

    assert processor.get_transcript(url) == "hello world"


def test_items_to_text_handles_object_snippets():
    """Support object-style transcript snippets from youtube-transcript-api"""
    class Snippet:
        def __init__(self, text):
            self.text = text

    items = [Snippet("hello"), Snippet("from"), Snippet("youtube")]
    assert VideoProcessor._items_to_text(items) == "hello from youtube"
