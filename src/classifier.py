"""LLM-based content classifier using Claude API."""

import os
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

import anthropic

from .storage import get_storage


@dataclass
class ContentInfo:
    """Information about content to be classified."""

    url: str
    content_type: str
    title: str | None = None
    author: str | None = None
    description: str | None = None
    author_channel: str | None = None

    def format_for_prompt(self) -> str:
        """Format content info for the LLM prompt."""
        parts = [f"Content type: {self.content_type}"]

        if self.title:
            parts.append(f"Title: {self.title}")
        if self.author:
            parts.append(f"Author/Channel: {self.author}")
        if self.description:
            parts.append(f"Description: {self.description}")

        parts.append(f"URL: {self.url}")
        return "\n".join(parts)


@dataclass
class ClassificationResult:
    """Result of LLM classification."""

    decision: Literal["allow", "block"]
    reason: str


CLASSIFICATION_PROMPT = """You are a productivity filter. Evaluate whether this content is productive (educational, professional, skill-building) or unproductive (entertainment, doomscrolling, time-wasting).

{profile_context}
{time_context}

{content}

Respond with ONLY one of these two formats (no other text):
ALLOW: <brief reason>
or
BLOCK: <brief reason>"""


OVERRIDE_PROMPT = """The user is trying to access blocked content and has provided a justification.
Your job is to be a skeptical but fair judge.

URL: {url}
Content: {content_description}
Original block reason: {block_reason}

User's argument:
{user_argument}

Evaluate if this is a legitimate productivity need or if the user is rationalizing distraction. Be strict but not unreasonable.

Respond with ONLY one of these two formats (no other text):
GRANTED: <reason>
or
DENIED: <reason why their argument doesn't hold up>"""


class Classifier:
    """LLM-based content classifier."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")

        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.model = "claude-3-5-haiku-latest"

    def _get_profile_context(self, config) -> str:
        """Get user profile context for the prompt."""
        role = config.profile.get("role", "")
        if role:
            return f"The user is a {role}. Consider their professional tools and resources as productive."
        return ""

    def _get_time_context(self) -> str:
        """Get time-aware context for the prompt."""
        storage = get_storage()
        config = storage.load_config()

        schedule = config.schedule
        tz_name = schedule.get("timezone", "UTC")
        context = schedule.get("context", "")

        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("UTC")

        now = datetime.now(tz)
        time_str = now.strftime("%I:%M %p (%A)")

        if context:
            return f"""Current time: {time_str}
User's schedule context:
"{context}"
"""
        else:
            return f"Current time: {time_str}"

    def _parse_response(self, response: str) -> tuple[Literal["allow", "block"], str]:
        """Parse the LLM response into decision and reason."""
        response = response.strip()

        if response.upper().startswith("ALLOW:"):
            return "allow", response[6:].strip()
        elif response.upper().startswith("BLOCK:"):
            return "block", response[6:].strip()
        elif response.upper().startswith("GRANTED:"):
            return "allow", response[8:].strip()
        elif response.upper().startswith("DENIED:"):
            return "block", response[7:].strip()
        else:
            # Default to block if response is malformed
            return "block", f"Unable to parse response: {response[:100]}"

    def classify(self, content: ContentInfo) -> ClassificationResult:
        """Classify content as productive or unproductive."""
        storage = get_storage()
        config = storage.load_config()
        profile_context = self._get_profile_context(config)
        time_context = self._get_time_context()

        prompt = CLASSIFICATION_PROMPT.format(
            profile_context=profile_context,
            time_context=time_context,
            content=content.format_for_prompt(),
        )

        message = self.client.messages.create(
            model=self.model,
            max_tokens=150,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = message.content[0].text
        decision, reason = self._parse_response(response_text)

        return ClassificationResult(decision=decision, reason=reason)

    def evaluate_override(
        self,
        url: str,
        content_description: str,
        block_reason: str,
        user_argument: str,
    ) -> ClassificationResult:
        """Evaluate a user's override argument."""
        prompt = OVERRIDE_PROMPT.format(
            url=url,
            content_description=content_description,
            block_reason=block_reason,
            user_argument=user_argument,
        )

        message = self.client.messages.create(
            model=self.model,
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )

        response_text = message.content[0].text
        decision, reason = self._parse_response(response_text)

        return ClassificationResult(decision=decision, reason=reason)


# Global classifier instance
_classifier: Classifier | None = None


def get_classifier() -> Classifier:
    """Get the global classifier instance."""
    global _classifier
    if _classifier is None:
        _classifier = Classifier()
    return _classifier
