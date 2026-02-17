"""YouTube metadata extractor."""

import re
from urllib.parse import parse_qs, urlparse

import httpx

from ..classifier import ContentInfo


class YouTubeExtractor:
    """Extract metadata from YouTube URLs."""

    OEMBED_URL = "https://www.youtube.com/oembed"

    # Patterns to extract video ID
    VIDEO_PATTERNS = [
        r"(?:youtube\.com/watch\?.*v=|youtu\.be/|youtube\.com/embed/|youtube\.com/v/)([a-zA-Z0-9_-]{11})",
    ]

    # Pattern for channel URLs
    CHANNEL_PATTERNS = [
        r"youtube\.com/(@[\w.-]+)",  # @handle format
        r"youtube\.com/channel/(UC[\w-]+)",  # channel ID format
        r"youtube\.com/c/([\w.-]+)",  # custom URL format
        r"youtube\.com/user/([\w.-]+)",  # legacy user format
    ]

    @classmethod
    def can_handle(cls, url: str) -> bool:
        """Check if this extractor can handle the URL."""
        parsed = urlparse(url)
        return parsed.netloc in ("youtube.com", "www.youtube.com", "youtu.be", "m.youtube.com")

    @classmethod
    def extract_video_id(cls, url: str) -> str | None:
        """Extract video ID from YouTube URL."""
        # Try query parameter first
        parsed = urlparse(url)
        if "v" in parse_qs(parsed.query):
            return parse_qs(parsed.query)["v"][0]

        # Try regex patterns
        for pattern in cls.VIDEO_PATTERNS:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        return None

    @classmethod
    def extract_channel(cls, url: str) -> str | None:
        """Extract channel identifier from YouTube URL."""
        for pattern in cls.CHANNEL_PATTERNS:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    @classmethod
    def get_cache_key(cls, url: str) -> str | None:
        """Get cache key for the URL."""
        video_id = cls.extract_video_id(url)
        if video_id:
            return f"youtube:{video_id}"

        channel = cls.extract_channel(url)
        if channel:
            return f"youtube:channel:{channel}"

        return None

    @classmethod
    async def extract(cls, url: str) -> ContentInfo:
        """Extract metadata from YouTube URL."""
        video_id = cls.extract_video_id(url)

        if video_id:
            return await cls._extract_video(url, video_id)

        channel = cls.extract_channel(url)
        if channel:
            return ContentInfo(
                url=url,
                content_type="YouTube Channel",
                title=channel,
                author=channel,
            )

        # Generic YouTube page
        return ContentInfo(
            url=url,
            content_type="YouTube Page",
        )

    @classmethod
    async def _extract_video(cls, url: str, video_id: str) -> ContentInfo:
        """Extract video metadata via oEmbed API."""
        video_url = f"https://www.youtube.com/watch?v={video_id}"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    cls.OEMBED_URL,
                    params={"url": video_url, "format": "json"},
                    timeout=5.0,
                )
                response.raise_for_status()
                data = response.json()

                # Extract channel handle from author_url
                author_channel = None
                author_url = data.get("author_url", "")
                if author_url:
                    channel = cls.extract_channel(author_url)
                    if channel:
                        author_channel = channel

                return ContentInfo(
                    url=url,
                    content_type="YouTube Video",
                    title=data.get("title"),
                    author=data.get("author_name"),
                    author_channel=author_channel,
                )

        except Exception:
            # Fallback if oEmbed fails
            return ContentInfo(
                url=url,
                content_type="YouTube Video",
                title=f"Video ID: {video_id}",
            )
