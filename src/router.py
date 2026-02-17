"""Request routing logic for neolobe."""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from .classifier import ClassificationResult, ContentInfo, get_classifier
from .extractors import YouTubeExtractor, TwitterExtractor, RedditExtractor, SpotifyExtractor
from .storage import get_storage


@dataclass
class RouteDecision:
    """Decision for how to handle a request."""

    action: Literal["allow", "block"]
    reason: str
    source: Literal["allowlist", "blocklist", "cache", "llm"]
    appealable: bool = True  # Can user request override?


class Router:
    """Routes requests based on allowlist, blocklist, cache, and LLM classification."""

    EXTRACTORS = [
        YouTubeExtractor,
        TwitterExtractor,
        RedditExtractor,
        SpotifyExtractor,
    ]

    def __init__(self):
        self.storage = get_storage()

    def _normalize_domain(self, domain: str) -> str:
        """Normalize domain by removing www. prefix."""
        if domain.startswith("www."):
            return domain[4:]
        return domain

    def _get_path_key(self, url: str) -> str:
        """Get domain/path key for path-based rules."""
        parsed = urlparse(url)
        domain = self._normalize_domain(parsed.netloc)
        path = parsed.path.rstrip("/")
        return f"{domain}{path}"

    def _check_path_allowlist(self, url: str, allowlist: list[str]) -> bool:
        """Check if URL matches any path in allowlist."""
        path_key = self._get_path_key(url)

        for pattern in allowlist:
            # Normalize pattern
            pattern = pattern.rstrip("/")
            if path_key == pattern or path_key.startswith(pattern + "/"):
                return True
        return False

    def _check_path_blocklist(self, url: str, blocklist: list[str]) -> bool:
        """Check if URL matches any path in blocklist."""
        path_key = self._get_path_key(url)

        for pattern in blocklist:
            pattern = pattern.rstrip("/")
            # For root paths like "facebook.com/", match the domain root
            if pattern.endswith(".com") or pattern.endswith(".org") or pattern.endswith(".net"):
                if path_key == pattern:
                    return True
            elif path_key == pattern or path_key.startswith(pattern + "/"):
                return True
        return False

    def _check_domain_list(self, url: str, domains: list[str]) -> bool:
        """Check if URL's domain matches any in the list."""
        parsed = urlparse(url)
        domain = self._normalize_domain(parsed.netloc)

        for pattern in domains:
            pattern = self._normalize_domain(pattern)
            if domain == pattern or domain.endswith("." + pattern):
                return True
        return False

    def _check_youtube_channel(self, url: str, channels: list[str]) -> bool:
        """Check if YouTube URL is for an allowed channel."""
        if not YouTubeExtractor.can_handle(url):
            return False

        channel = YouTubeExtractor.extract_channel(url)
        if channel:
            # Normalize channel handles
            channel_lower = channel.lower().lstrip("@")
            for allowed in channels:
                allowed_lower = allowed.lower().lstrip("@")
                if channel_lower == allowed_lower:
                    return True
        return False

    def _check_twitter_user(self, url: str, users: list[str]) -> bool:
        """Check if Twitter URL is for an allowed user."""
        if not TwitterExtractor.can_handle(url):
            return False

        username = TwitterExtractor.extract_username(url)
        if username:
            username_lower = username.lower()
            for allowed in users:
                if username_lower == allowed.lower():
                    return True
        return False

    def _get_extractor(self, url: str):
        """Get the appropriate extractor for a URL."""
        for extractor in self.EXTRACTORS:
            if extractor.can_handle(url):
                return extractor
        return None

    def _get_cache_key(self, url: str) -> str:
        """Get the cache key for a URL."""
        extractor = self._get_extractor(url)
        if extractor:
            key = extractor.get_cache_key(url)
            if key:
                return key

        # Fall back to domain-based key
        parsed = urlparse(url)
        domain = self._normalize_domain(parsed.netloc)
        return f"domain:{domain}"

    async def route(self, url: str) -> RouteDecision:
        """Determine how to handle a request."""
        config = self.storage.load_config()
        allowlist = config.allowlist
        blocklist = config.blocklist

        # 1. Check path allowlist first (most specific)
        if self._check_path_allowlist(url, allowlist.get("paths", [])):
            return RouteDecision(
                action="allow",
                reason="Path in allowlist",
                source="allowlist",
            )

        # 2. Check path blocklist
        if self._check_path_blocklist(url, blocklist.get("paths", [])):
            return RouteDecision(
                action="block",
                reason="Path in blocklist",
                source="blocklist",
                appealable=False,  # Explicit blocks can't be appealed
            )

        # 3. Check YouTube channel allowlist
        if self._check_youtube_channel(url, allowlist.get("youtube_channels", [])):
            return RouteDecision(
                action="allow",
                reason="YouTube channel in allowlist",
                source="allowlist",
            )

        # 4. Check Twitter user allowlist
        if self._check_twitter_user(url, allowlist.get("twitter_users", [])):
            return RouteDecision(
                action="allow",
                reason="Twitter user in allowlist",
                source="allowlist",
            )

        # 5. Check domain allowlist
        if self._check_domain_list(url, allowlist.get("domains", [])):
            return RouteDecision(
                action="allow",
                reason="Domain in allowlist",
                source="allowlist",
            )

        # 6. Check domain blocklist
        if self._check_domain_list(url, blocklist.get("domains", [])):
            return RouteDecision(
                action="block",
                reason="Domain in blocklist",
                source="blocklist",
                appealable=False,  # Explicit blocks can't be appealed
            )

        # 7. Determine cache key
        extractor = self._get_extractor(url)
        if extractor:
            cache_key = extractor.get_cache_key(url)
            if not cache_key:
                # Extractor recognises the domain but can't extract a content
                # key (e.g. YouTube internal API / asset URLs). These are
                # infrastructure requests, not user-facing content — allow them
                # through without LLM classification.
                return RouteDecision(
                    action="allow",
                    reason="Internal service request",
                    source="allowlist",
                )
        else:
            parsed = urlparse(url)
            cache_key = f"domain:{self._normalize_domain(parsed.netloc)}"

        # 8. Check cache
        cached = self.storage.get_cached_decision(cache_key)
        if cached:
            return RouteDecision(
                action=cached.decision,
                reason=cached.reason,
                source="cache",
                appealable=cached.decision == "block",
            )

        # 9. Call LLM classifier
        return await self._classify_with_llm(
            url, cache_key, allowlist.get("youtube_channels", [])
        )

    async def _classify_with_llm(
        self, url: str, cache_key: str, youtube_channels: list[str] | None = None
    ) -> RouteDecision:
        """Classify URL using LLM and cache the result."""
        # Extract metadata
        extractor = self._get_extractor(url)
        if extractor:
            content = await extractor.extract(url)
        else:
            # Generic content for unknown sites
            parsed = urlparse(url)
            content = ContentInfo(
                url=url,
                content_type="Web Page",
                title=parsed.netloc,
            )

        # Check if video is from an allowlisted YouTube channel
        if youtube_channels and content.author_channel:
            channel_lower = content.author_channel.lower().lstrip("@")
            for allowed in youtube_channels:
                if channel_lower == allowed.lower().lstrip("@"):
                    self.storage.cache_decision(
                        key=cache_key,
                        decision="allow",
                        reason="Video from allowlisted YouTube channel",
                        source="allowlist",
                    )
                    return RouteDecision(
                        action="allow",
                        reason="Video from allowlisted YouTube channel",
                        source="allowlist",
                    )

        # Classify
        try:
            classifier = get_classifier()
            result = classifier.classify(content)

            # Cache the result
            self.storage.cache_decision(
                key=cache_key,
                decision=result.decision,
                reason=result.reason,
                source="llm",
            )

            return RouteDecision(
                action=result.decision,
                reason=result.reason,
                source="llm",
                appealable=result.decision == "block",
            )
        except Exception as e:
            # On classifier error, default to block (fail closed)
            return RouteDecision(
                action="block",
                reason=f"Classification error: {str(e)}",
                source="llm",
                appealable=True,
            )


# Global router instance
_router: Router | None = None


def get_router() -> Router:
    """Get the global router instance."""
    global _router
    if _router is None:
        _router = Router()
    return _router
