"""Reddit metadata extractor."""

import re
from urllib.parse import urlparse

import httpx

from ..classifier import ContentInfo


class RedditExtractor:
    """Extract metadata from Reddit URLs."""

    # Pattern for subreddit
    SUBREDDIT_PATTERN = r"^/r/([a-zA-Z0-9_]+)"

    # Pattern for post
    POST_PATTERN = r"^/r/([a-zA-Z0-9_]+)/comments/([a-zA-Z0-9]+)"

    # Pattern for user profile
    USER_PATTERN = r"^/u(?:ser)?/([a-zA-Z0-9_-]+)"

    @classmethod
    def can_handle(cls, url: str) -> bool:
        """Check if this extractor can handle the URL."""
        parsed = urlparse(url)
        return parsed.netloc in (
            "reddit.com",
            "www.reddit.com",
            "old.reddit.com",
            "new.reddit.com",
        )

    @classmethod
    def extract_subreddit(cls, url: str) -> str | None:
        """Extract subreddit name from Reddit URL."""
        parsed = urlparse(url)
        match = re.match(cls.SUBREDDIT_PATTERN, parsed.path)
        if match:
            return match.group(1)
        return None

    @classmethod
    def extract_post_id(cls, url: str) -> tuple[str, str] | None:
        """Extract subreddit and post ID from Reddit URL."""
        parsed = urlparse(url)
        match = re.match(cls.POST_PATTERN, parsed.path)
        if match:
            return match.group(1), match.group(2)
        return None

    @classmethod
    def extract_user(cls, url: str) -> str | None:
        """Extract username from Reddit URL."""
        parsed = urlparse(url)
        match = re.match(cls.USER_PATTERN, parsed.path)
        if match:
            return match.group(1)
        return None

    @classmethod
    def get_cache_key(cls, url: str) -> str | None:
        """Get cache key for the URL."""
        post_info = cls.extract_post_id(url)
        if post_info:
            subreddit, post_id = post_info
            return f"reddit:post:{post_id}"

        subreddit = cls.extract_subreddit(url)
        if subreddit:
            return f"reddit:subreddit:{subreddit.lower()}"

        user = cls.extract_user(url)
        if user:
            return f"reddit:user:{user.lower()}"

        return None

    @classmethod
    async def extract(cls, url: str) -> ContentInfo:
        """Extract metadata from Reddit URL."""
        post_info = cls.extract_post_id(url)
        if post_info:
            return await cls._extract_post(url, *post_info)

        subreddit = cls.extract_subreddit(url)
        if subreddit:
            return ContentInfo(
                url=url,
                content_type="Reddit Subreddit",
                title=f"r/{subreddit}",
            )

        user = cls.extract_user(url)
        if user:
            return ContentInfo(
                url=url,
                content_type="Reddit User Profile",
                title=f"u/{user}",
                author=f"u/{user}",
            )

        # Generic Reddit page
        return ContentInfo(
            url=url,
            content_type="Reddit Page",
        )

    @classmethod
    async def _extract_post(cls, url: str, subreddit: str, post_id: str) -> ContentInfo:
        """Extract post metadata via Reddit JSON API."""
        # Reddit provides JSON by appending .json to the URL
        json_url = f"https://www.reddit.com/r/{subreddit}/comments/{post_id}.json"

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    json_url,
                    headers={"User-Agent": "neolobe/1.0"},
                    timeout=5.0,
                    follow_redirects=True,
                )
                response.raise_for_status()
                data = response.json()

                # Reddit returns an array, first element contains post data
                if isinstance(data, list) and len(data) > 0:
                    post_data = data[0]["data"]["children"][0]["data"]
                    return ContentInfo(
                        url=url,
                        content_type="Reddit Post",
                        title=post_data.get("title"),
                        author=f"u/{post_data.get('author', 'unknown')}",
                        description=f"r/{subreddit}",
                    )

        except Exception:
            pass

        # Fallback if API fails
        return ContentInfo(
            url=url,
            content_type="Reddit Post",
            title=f"Post in r/{subreddit}",
            description=f"r/{subreddit}",
        )
