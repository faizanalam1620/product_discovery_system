# agents/youtube_agent/video_processor.py
"""YouTube video processor for extracting transcripts and metadata"""
import re
import time
from xml.etree.ElementTree import ParseError
from typing import Optional, Dict
from youtube_transcript_api import (
    YouTubeTranscriptApiException,
    YouTubeTranscriptApi,
)
from core.config import Config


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

    def _handle_transcript_error(self, e: Exception, video_id: str) -> Optional[str]:
        """Handle YouTube Transcript API errors"""
        error_text = str(e).lower()

        # Check specific error types based on error message
        if "no transcript found" in error_text or "no element found" in error_text:
            # No captions available - try next video
            return None
        elif "too many requests" in error_text or "429" in error_text:
            # Rate limit - return None to trigger retry with backoff
            return None
        elif "transcripts disabled" in error_text:
            raise ValueError(f"Transcripts are disabled for video: {video_id}")
        elif "video unavailable" in error_text:
            raise ValueError(f"Video is unavailable: {video_id}")
        else:
            return f"Failed to fetch transcript: {str(e)}"

    def _fetch_single_language(self, video_id: str, language: str) -> Optional[str]:
        """Fetch transcript for a single language"""
        try:
            # Create instance and fetch
            api = YouTubeTranscriptApi()
            transcript_list = api.fetch(video_id, languages=[language])
            text = " ".join(item["text"] for item in transcript_list).strip()
            if text:
                return text
            return "Received an empty transcript from YouTube."
        except YouTubeTranscriptApiException as e:
            return self._handle_transcript_error(e, video_id)
        except Exception as e:
            return f"Failed to fetch transcript: {str(e)}"

    def _try_fetch_transcript(self, video_id: str, languages: tuple[str, ...]) -> tuple[bool, Optional[str]]:
        """Try to fetch transcript from any of the specified languages

        Returns:
            (success: bool, result: Optional[str], error: Optional[str])
            - success: True if transcript was found, False otherwise
            - result: The transcript text if found, None otherwise
            - error: The actual error message if failed
        """
        for lang in languages:
            try:
                # Create instance and fetch with single language
                api = YouTubeTranscriptApi()
                transcript_list = api.fetch(video_id, languages=[lang])
                text = " ".join(item["text"] for item in transcript_list).strip()
                if text:
                    return (True, text, None)
                # Empty transcript - try next language
                continue

            except YouTubeTranscriptApiException as e:
                # Check error type
                error_text = str(e).lower()

                # Rate limit - return None to trigger retry with backoff
                if "too many requests" in error_text or "429" in error_text:
                    print(f"Rate limit hit: {str(e)}")
                    return (False, None, "Rate limit: " + str(e))

                # No transcript available - try next language
                elif "no transcript found" in error_text or "no element found" in error_text:
                    continue

                # Fatal errors - don't retry, just pass through
                elif "video unavailable" in error_text or "could not find video" in error_text:
                    raise ValueError("Video unavailable or not found: " + str(e))
                elif "transcripts disabled" in error_text:
                    raise ValueError("Subtitles are disabled for this video")

                # Other error - pass through
                else:
                    raise ValueError("YouTube API error: " + str(e))

            except Exception as e:
                # Unexpected error - pass through
                raise ValueError("Unexpected error: " + str(e))

        # No transcript found in any language
        return (False, None, "No transcript available in any language")

    def get_transcript(self, url: str, language: Optional[str] = None) -> str:
        """Fetch transcript from YouTube video"""
        video_id = self.extract_video_id(url)
        if not video_id:
            raise ValueError(f"Could not extract video ID from URL: {url}")

        # Use specified language, or accept any available language
        if language:
            languages = (language,)
        elif Config.TRANSCRIPT_LANGUAGES:
            languages = tuple(Config.TRANSCRIPT_LANGUAGES)
        else:
            # Empty list = accept first available language (no language restriction)
            languages = ()  # Empty tuple means API will return default/first available

        retry_attempts = max(3, Config.TRANSCRIPT_RETRY_ATTEMPTS)

        for attempt in range(retry_attempts):
            success, transcript_text, error_msg = self._try_fetch_transcript(video_id, languages)

            # Success - return the transcript
            if success:
                return transcript_text

            # Error - wait and retry
            if attempt < retry_attempts - 1:
                wait_time = min(2 ** attempt, 30)  # Exponential backoff
                print(f"Error detected: {error_msg}. Waiting {wait_time}s before retry...")
                time.sleep(wait_time)

        # All retries failed - raise error with actual message if available
        if error_msg:
            raise ValueError(error_msg)
        else:
            raise ValueError("No transcript found after trying all available languages")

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
