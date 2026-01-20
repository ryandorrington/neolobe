"""Spotify metadata extractor."""

import re
from urllib.parse import urlparse

import httpx

from ..classifier import ContentInfo


class SpotifyExtractor:
    """Extract metadata from Spotify URLs."""

    OEMBED_URL = "https://open.spotify.com/oembed"

    # Patterns for different Spotify content types
    EPISODE_PATTERN = r"^/episode/([a-zA-Z0-9]+)"
    SHOW_PATTERN = r"^/show/([a-zA-Z0-9]+)"
    TRACK_PATTERN = r"^/track/([a-zA-Z0-9]+)"
    ALBUM_PATTERN = r"^/album/([a-zA-Z0-9]+)"
    ARTIST_PATTERN = r"^/artist/([a-zA-Z0-9]+)"
    PLAYLIST_PATTERN = r"^/playlist/([a-zA-Z0-9]+)"

    @classmethod
    def can_handle(cls, url: str) -> bool:
        """Check if this extractor can handle the URL."""
        parsed = urlparse(url)
        return parsed.netloc in ("open.spotify.com", "spotify.com")

    @classmethod
    def get_content_type(cls, url: str) -> tuple[str, str] | None:
        """Get content type and ID from Spotify URL."""
        parsed = urlparse(url)
        path = parsed.path

        patterns = [
            (cls.EPISODE_PATTERN, "episode"),
            (cls.SHOW_PATTERN, "show"),
            (cls.TRACK_PATTERN, "track"),
            (cls.ALBUM_PATTERN, "album"),
            (cls.ARTIST_PATTERN, "artist"),
            (cls.PLAYLIST_PATTERN, "playlist"),
        ]

        for pattern, content_type in patterns:
            match = re.match(pattern, path)
            if match:
                return content_type, match.group(1)

        return None

    @classmethod
    def get_cache_key(cls, url: str) -> str | None:
        """Get cache key for the URL."""
        content_info = cls.get_content_type(url)
        if content_info:
            content_type, content_id = content_info
            return f"spotify:{content_type}:{content_id}"
        return None

    @classmethod
    async def extract(cls, url: str) -> ContentInfo:
        """Extract metadata from Spotify URL."""
        content_info = cls.get_content_type(url)

        if not content_info:
            return ContentInfo(
                url=url,
                content_type="Spotify Page",
            )

        content_type, content_id = content_info

        # Use oEmbed API for metadata
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    cls.OEMBED_URL,
                    params={"url": url},
                    timeout=5.0,
                )
                response.raise_for_status()
                data = response.json()

                # oEmbed title format varies by content type
                title = data.get("title", "")

                # Parse title for different content types
                if content_type == "episode":
                    # Episode titles are usually "Episode Name - Show Name"
                    parts = title.rsplit(" - ", 1)
                    if len(parts) == 2:
                        return ContentInfo(
                            url=url,
                            content_type="Spotify Podcast Episode",
                            title=parts[0],
                            author=parts[1],
                        )
                    return ContentInfo(
                        url=url,
                        content_type="Spotify Podcast Episode",
                        title=title,
                    )

                elif content_type == "show":
                    return ContentInfo(
                        url=url,
                        content_type="Spotify Podcast",
                        title=title,
                    )

                elif content_type == "track":
                    # Track titles are usually "Song Name - Artist Name"
                    parts = title.rsplit(" - ", 1)
                    if len(parts) == 2:
                        return ContentInfo(
                            url=url,
                            content_type="Spotify Track",
                            title=parts[0],
                            author=parts[1],
                        )
                    return ContentInfo(
                        url=url,
                        content_type="Spotify Track",
                        title=title,
                    )

                elif content_type == "album":
                    return ContentInfo(
                        url=url,
                        content_type="Spotify Album",
                        title=title,
                    )

                elif content_type == "artist":
                    return ContentInfo(
                        url=url,
                        content_type="Spotify Artist",
                        title=title,
                        author=title,
                    )

                elif content_type == "playlist":
                    return ContentInfo(
                        url=url,
                        content_type="Spotify Playlist",
                        title=title,
                    )

        except Exception:
            pass

        # Fallback if oEmbed fails
        type_names = {
            "episode": "Spotify Podcast Episode",
            "show": "Spotify Podcast",
            "track": "Spotify Track",
            "album": "Spotify Album",
            "artist": "Spotify Artist",
            "playlist": "Spotify Playlist",
        }

        return ContentInfo(
            url=url,
            content_type=type_names.get(content_type, "Spotify Content"),
            title=f"{content_type.title()} ID: {content_id}",
        )
