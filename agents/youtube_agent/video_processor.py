# agents/youtube_agent/video_processor.py
"""YouTube video processor for extracting transcripts and metadata"""
import logging
import re
import time
from typing import Any, Dict, Iterable, Optional
from youtube_transcript_api import (
    CouldNotRetrieveTranscript,
    IpBlocked,
    NoTranscriptFound,
    PoTokenRequired,
    RequestBlocked,
    TranscriptsDisabled,
    VideoUnavailable,
    VideoUnplayable,
    YouTubeDataUnparsable,
    YouTubeRequestFailed,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)
from core.config import Config

logger = logging.getLogger(__name__)


class VideoProcessor:
    """Process YouTube videos and extract transcripts"""

    def extract_video_id(self, url: str) -> Optional[str]:
        """Extract video ID from YouTube URL"""
        patterns = [
            r'(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})',
            r'(?:youtube\.com\/embed\/)([a-zA-Z0-9_-]{11})',
            r'(?:youtube\.com\/v\/)([a-zA-Z0-9_-]{11})',
        ]
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    @staticmethod
    def _items_to_text(items: Iterable[Any]) -> str:
        """Convert transcript items to a single text block."""
        parts = []
        for item in items:
            if isinstance(item, dict):
                text = item.get("text", "")
            else:
                text = getattr(item, "text", "")
            if text:
                parts.append(text)
        return " ".join(parts).strip()

    def _format_transcript_error(self, e: Exception, video_id: str) -> str:
        """Normalize transcript errors into actionable messages."""
        if isinstance(e, TranscriptsDisabled):
            return f"Transcripts are disabled for video: {video_id}"
        if isinstance(e, (VideoUnavailable, VideoUnplayable)):
            return f"Video is unavailable or unplayable: {video_id}"
        if isinstance(e, (RequestBlocked, IpBlocked, PoTokenRequired)):
            return (
                "Transcript fetch was blocked by YouTube from this environment "
                "(IP/session/captcha restriction)."
            )
        if isinstance(e, (CouldNotRetrieveTranscript, YouTubeDataUnparsable)):
            error_text = str(e).lower()
            if "no element found" in error_text:
                return "YouTube returned an empty transcript payload for this video."
            return f"Could not retrieve transcript: {str(e)}"
        if isinstance(e, YouTubeRequestFailed):
            return f"YouTube request failed while fetching transcript: {str(e)}"
        if isinstance(e, NoTranscriptFound):
            return "No transcript available"
        if isinstance(e, YouTubeTranscriptApiException):
            return f"YouTube transcript API error: {str(e)}"
        if "no element found" in str(e).lower():
            return "YouTube returned an empty transcript payload for this video."
        return f"Failed to fetch transcript: {str(e)}"

    def _fetch_with_fallbacks(self, video_id: str, languages: tuple[str, ...]) -> str:
        """Fetch transcript with language and translation fallbacks."""
        api = YouTubeTranscriptApi()

        # First try direct fetch for preferred languages.
        if languages:
            try:
                fetched = api.fetch(video_id, languages=languages)
                text = self._items_to_text(fetched)
                if text:
                    return text
            except NoTranscriptFound:
                pass

        transcript_list = api.list(video_id)
        selected = None
        if languages:
            try:
                selected = transcript_list.find_manually_created_transcript(list(languages))
            except NoTranscriptFound:
                selected = None
            if selected is None:
                try:
                    selected = transcript_list.find_generated_transcript(list(languages))
                except NoTranscriptFound:
                    selected = None

        # If no preferred language exists, use first available transcript.
        if selected is None:
            selected = next(iter(transcript_list), None)

        if selected is None:
            raise NoTranscriptFound(video_id, list(languages), transcript_list)

        fetched = selected.fetch()
        text = self._items_to_text(fetched)
        if text:
            return text

        # Last fallback: translate to English when possible.
        if selected.is_translatable:
            translated = selected.translate("en").fetch()
            translated_text = self._items_to_text(translated)
            if translated_text:
                return translated_text

        raise NoTranscriptFound(video_id, list(languages), transcript_list)

    def get_transcript(self, url: str, language: Optional[str] = None) -> str:
        """Fetch transcript from YouTube video"""
        video_id = self.extract_video_id(url)
        if not video_id:
            raise ValueError(f"Could not extract video ID from URL: {url}")

        if language:
            languages = (language,)
        elif Config.TRANSCRIPT_LANGUAGES:
            languages = tuple(Config.TRANSCRIPT_LANGUAGES)
        else:
            languages = ()

        retry_attempts = max(1, Config.TRANSCRIPT_RETRY_ATTEMPTS)
        last_error = "No transcript available"
        for attempt in range(retry_attempts):
            try:
                return self._fetch_with_fallbacks(video_id, languages)
            except Exception as e:
                last_error = self._format_transcript_error(e, video_id)
                if attempt < retry_attempts - 1:
                    wait_time = min(2 ** attempt, 5)
                    logger.warning(
                        "Transcript fetch failed for video %s (attempt %d/%d): %s. Retrying in %ss",
                        video_id,
                        attempt + 1,
                        retry_attempts,
                        last_error,
                        wait_time,
                    )
                    time.sleep(wait_time)

        raise ValueError(last_error)

    def get_video_info(self, url: str) -> Dict[str, str]:
        """Get basic video information"""
        video_id = self.extract_video_id(url)

        # Try to get video title from transcript API
        # Note: The transcript API doesn't provide video metadata like title
        # We would need YouTube Data API or pytube for that
        # For now, return basic info
        return {
            "video_id": video_id,
            "url": url,
            "title": None,  # Would need YouTube Data API to fetch
            "channel_name": None,
        }
