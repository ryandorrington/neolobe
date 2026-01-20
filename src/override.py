"""Override challenge flow for neolobe."""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from .classifier import ContentInfo, get_classifier
from .extractors import YouTubeExtractor, TwitterExtractor, RedditExtractor, SpotifyExtractor
from .storage import get_storage


@dataclass
class OverrideResult:
    """Result of an override attempt."""

    granted: bool
    reason: str


class OverrideHandler:
    """Handles override challenge requests."""

    EXTRACTORS = [
        YouTubeExtractor,
        TwitterExtractor,
        RedditExtractor,
        SpotifyExtractor,
    ]

    MIN_ARGUMENT_LENGTH = 50

    def __init__(self):
        self.storage = get_storage()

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
        domain = parsed.netloc
        if domain.startswith("www."):
            domain = domain[4:]
        return f"domain:{domain}"

    async def _get_content_description(self, url: str) -> str:
        """Get a description of the content for the LLM."""
        extractor = self._get_extractor(url)
        if extractor:
            content = await extractor.extract(url)
            return content.format_for_prompt()

        parsed = urlparse(url)
        return f"Web page at {parsed.netloc}"

    def validate_argument(self, argument: str) -> tuple[bool, str]:
        """Validate the user's override argument."""
        if not argument or not argument.strip():
            return False, "Argument cannot be empty"

        argument = argument.strip()

        if len(argument) < self.MIN_ARGUMENT_LENGTH:
            return False, f"Argument must be at least {self.MIN_ARGUMENT_LENGTH} characters"

        return True, ""

    async def process_override(
        self,
        url: str,
        argument: str,
        original_block_reason: str,
    ) -> OverrideResult:
        """Process an override request."""
        # Validate argument
        valid, error = self.validate_argument(argument)
        if not valid:
            return OverrideResult(granted=False, reason=error)

        # Get content description
        content_description = await self._get_content_description(url)

        # Evaluate with LLM
        try:
            classifier = get_classifier()
            result = classifier.evaluate_override(
                url=url,
                content_description=content_description,
                block_reason=original_block_reason,
                user_argument=argument.strip(),
            )

            granted = result.decision == "allow"

            # Log the attempt
            self.storage.log_override_attempt(
                url=url,
                argument=argument.strip(),
                granted=granted,
                reason=result.reason,
            )

            # If granted, update the cache
            if granted:
                cache_key = self._get_cache_key(url)
                self.storage.cache_decision(
                    key=cache_key,
                    decision="allow",
                    reason=f"Override granted: {result.reason}",
                    source="override",
                )

            return OverrideResult(granted=granted, reason=result.reason)

        except Exception as e:
            # Log failed attempt
            self.storage.log_override_attempt(
                url=url,
                argument=argument.strip(),
                granted=False,
                reason=f"Error: {str(e)}",
            )

            return OverrideResult(
                granted=False,
                reason=f"Error processing override: {str(e)}",
            )


# Global handler instance
_handler: OverrideHandler | None = None


def get_override_handler() -> OverrideHandler:
    """Get the global override handler instance."""
    global _handler
    if _handler is None:
        _handler = OverrideHandler()
    return _handler
