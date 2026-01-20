"""Twitter/X metadata extractor."""

import re
from urllib.parse import urlparse

from ..classifier import ContentInfo


class TwitterExtractor:
    """Extract metadata from Twitter/X URLs."""

    # Pattern to extract username from profile URL
    PROFILE_PATTERN = r"^/([a-zA-Z0-9_]+)/?$"

    # Pattern to extract tweet
    TWEET_PATTERN = r"^/([a-zA-Z0-9_]+)/status/(\d+)"

    @classmethod
    def can_handle(cls, url: str) -> bool:
        """Check if this extractor can handle the URL."""
        parsed = urlparse(url)
        return parsed.netloc in (
            "twitter.com",
            "www.twitter.com",
            "x.com",
            "www.x.com",
            "mobile.twitter.com",
            "mobile.x.com",
        )

    @classmethod
    def extract_username(cls, url: str) -> str | None:
        """Extract username from Twitter URL."""
        parsed = urlparse(url)
        path = parsed.path

        # Check profile pattern
        match = re.match(cls.PROFILE_PATTERN, path)
        if match:
            username = match.group(1)
            # Filter out known non-user paths
            if username.lower() not in (
                "home",
                "explore",
                "search",
                "notifications",
                "messages",
                "settings",
                "i",
                "compose",
            ):
                return username

        # Check tweet pattern (also extracts username)
        match = re.match(cls.TWEET_PATTERN, path)
        if match:
            return match.group(1)

        return None

    @classmethod
    def extract_tweet_id(cls, url: str) -> str | None:
        """Extract tweet ID from Twitter URL."""
        parsed = urlparse(url)
        match = re.match(cls.TWEET_PATTERN, parsed.path)
        if match:
            return match.group(2)
        return None

    @classmethod
    def get_cache_key(cls, url: str) -> str | None:
        """Get cache key for the URL."""
        tweet_id = cls.extract_tweet_id(url)
        if tweet_id:
            return f"twitter:tweet:{tweet_id}"

        username = cls.extract_username(url)
        if username:
            return f"twitter:user:{username.lower()}"

        return None

    @classmethod
    async def extract(cls, url: str) -> ContentInfo:
        """Extract metadata from Twitter URL."""
        username = cls.extract_username(url)
        tweet_id = cls.extract_tweet_id(url)

        if tweet_id:
            return ContentInfo(
                url=url,
                content_type="Tweet",
                author=f"@{username}" if username else None,
                description=f"Tweet ID: {tweet_id}",
            )

        if username:
            return ContentInfo(
                url=url,
                content_type="Twitter Profile",
                title=f"@{username}",
                author=f"@{username}",
            )

        # Generic Twitter page (home, explore, etc.)
        parsed = urlparse(url)
        return ContentInfo(
            url=url,
            content_type="Twitter Page",
            title=parsed.path.strip("/") or "Home",
        )
