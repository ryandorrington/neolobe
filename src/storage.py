"""File-based storage for neolobe configuration and cache."""

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import yaml

NEOLOBE_DIR = Path.home() / ".neolobe"
CONFIG_FILE = NEOLOBE_DIR / "config.yaml"
CACHE_FILE = NEOLOBE_DIR / "cache.json"
OVERRIDES_FILE = NEOLOBE_DIR / "overrides.jsonl"


@dataclass
class CacheEntry:
    """A cached LLM decision."""

    decision: Literal["allow", "block"]
    reason: str
    source: Literal["llm", "override"]
    created_at: str

    def to_dict(self) -> dict:
        return {
            "decision": self.decision,
            "reason": self.reason,
            "source": self.source,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CacheEntry":
        return cls(
            decision=data["decision"],
            reason=data["reason"],
            source=data["source"],
            created_at=data["created_at"],
        )


@dataclass
class OverrideAttempt:
    """A logged override attempt."""

    url: str
    argument: str
    granted: bool
    reason: str
    created_at: str

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "argument": self.argument,
            "granted": self.granted,
            "reason": self.reason,
            "created_at": self.created_at,
        }


@dataclass
class Config:
    """neolobe configuration."""

    allowlist: dict = field(default_factory=lambda: {
        "domains": [],
        "paths": [],
        "youtube_channels": [],
        "twitter_users": [],
    })
    blocklist: dict = field(default_factory=lambda: {
        "domains": [],
        "paths": [],
    })
    schedule: dict = field(default_factory=lambda: {
        "timezone": "America/Los_Angeles",
        "context": "",
    })
    profile: dict = field(default_factory=lambda: {
        "role": "",
    })

    def to_dict(self) -> dict:
        return {
            "allowlist": self.allowlist,
            "blocklist": self.blocklist,
            "schedule": self.schedule,
            "profile": self.profile,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        return cls(
            allowlist=data.get("allowlist", {
                "domains": [],
                "paths": [],
                "youtube_channels": [],
                "twitter_users": [],
            }),
            blocklist=data.get("blocklist", {
                "domains": [],
                "paths": [],
            }),
            schedule=data.get("schedule", {
                "timezone": "America/Los_Angeles",
                "context": "",
            }),
            profile=data.get("profile", {
                "role": "",
            }),
        )


class Storage:
    """Manages file-based storage for neolobe."""

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir or NEOLOBE_DIR
        self.config_file = self.base_dir / "config.yaml"
        self.cache_file = self.base_dir / "cache.json"
        self.overrides_file = self.base_dir / "overrides.jsonl"
        self._ensure_dir()

    def _ensure_dir(self) -> None:
        """Ensure the neolobe directory exists."""
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _now_iso(self) -> str:
        """Return current UTC time in ISO format."""
        return datetime.now(timezone.utc).isoformat()

    # --- Config Operations ---

    def load_config(self) -> Config:
        """Load configuration from YAML file."""
        if not self.config_file.exists():
            return self._create_default_config()

        with open(self.config_file) as f:
            data = yaml.safe_load(f) or {}
        return Config.from_dict(data)

    def save_config(self, config: Config) -> None:
        """Save configuration to YAML file."""
        with open(self.config_file, "w") as f:
            yaml.dump(config.to_dict(), f, default_flow_style=False, sort_keys=False)

    def _create_default_config(self) -> Config:
        """Create and save default configuration."""
        config = Config(
            allowlist={
                "domains": [
                    "github.com",
                    "gitlab.com",
                    "stackoverflow.com",
                    "stackexchange.com",
                    "arxiv.org",
                    "scholar.google.com",
                    "docs.python.org",
                    "developer.mozilla.org",
                    "wikipedia.org",
                    "notion.so",
                    "linear.app",
                    "figma.com",
                    "localhost",
                    "127.0.0.1",
                    "googlevideo.com",
                    "ytimg.com",
                    "ggpht.com",
                    "gstatic.com",
                    "googleapis.com",
                    "google.com",
                    "googleusercontent.com",
                ],
                "paths": [
                    "facebook.com/marketplace",
                ],
                "youtube_channels": [],
                "twitter_users": [],
            },
            blocklist={
                "domains": [
                    "instagram.com",
                    "tiktok.com",
                    "netflix.com",
                    "twitch.tv",
                ],
                "paths": [
                    "facebook.com/",
                    "facebook.com/watch",
                    "facebook.com/gaming",
                ],
            },
            schedule={
                "timezone": "America/Los_Angeles",
                "context": "",
            },
            profile={
                "role": "",
            },
        )
        self.save_config(config)
        return config

    # --- Allowlist/Blocklist Operations ---

    def add_to_allowlist(
        self,
        domain: str | None = None,
        path: str | None = None,
        youtube_channel: str | None = None,
        twitter_user: str | None = None,
    ) -> None:
        """Add an entry to the allowlist."""
        config = self.load_config()

        if domain and domain not in config.allowlist["domains"]:
            config.allowlist["domains"].append(domain)
        if path and path not in config.allowlist["paths"]:
            config.allowlist["paths"].append(path)
        if youtube_channel and youtube_channel not in config.allowlist["youtube_channels"]:
            config.allowlist["youtube_channels"].append(youtube_channel)
        if twitter_user and twitter_user not in config.allowlist["twitter_users"]:
            config.allowlist["twitter_users"].append(twitter_user)

        self.save_config(config)

    def remove_from_allowlist(self, pattern: str) -> bool:
        """Remove an entry from the allowlist. Returns True if found and removed."""
        config = self.load_config()
        removed = False

        for key in ["domains", "paths", "youtube_channels", "twitter_users"]:
            if pattern in config.allowlist.get(key, []):
                config.allowlist[key].remove(pattern)
                removed = True

        if removed:
            self.save_config(config)
        return removed

    def add_to_blocklist(
        self,
        domain: str | None = None,
        path: str | None = None,
    ) -> None:
        """Add an entry to the blocklist."""
        config = self.load_config()

        if domain and domain not in config.blocklist["domains"]:
            config.blocklist["domains"].append(domain)
        if path and path not in config.blocklist["paths"]:
            config.blocklist["paths"].append(path)

        self.save_config(config)

    def remove_from_blocklist(self, pattern: str) -> bool:
        """Remove an entry from the blocklist. Returns True if found and removed."""
        config = self.load_config()
        removed = False

        for key in ["domains", "paths"]:
            if pattern in config.blocklist.get(key, []):
                config.blocklist[key].remove(pattern)
                removed = True

        if removed:
            self.save_config(config)
        return removed

    # --- Cache Operations ---

    def _load_cache(self) -> dict[str, dict]:
        """Load the cache file."""
        if not self.cache_file.exists():
            return {}

        with open(self.cache_file) as f:
            return json.load(f)

    def _save_cache(self, cache: dict[str, dict]) -> None:
        """Save the cache file."""
        with open(self.cache_file, "w") as f:
            json.dump(cache, f, indent=2)

    def get_cached_decision(self, key: str) -> CacheEntry | None:
        """Get a cached decision by key."""
        cache = self._load_cache()
        if key in cache:
            return CacheEntry.from_dict(cache[key])
        return None

    def cache_decision(
        self,
        key: str,
        decision: Literal["allow", "block"],
        reason: str,
        source: Literal["llm", "override"] = "llm",
    ) -> None:
        """Cache a decision."""
        cache = self._load_cache()
        cache[key] = CacheEntry(
            decision=decision,
            reason=reason,
            source=source,
            created_at=self._now_iso(),
        ).to_dict()
        self._save_cache(cache)

    def list_cache(self, search: str | None = None) -> list[tuple[str, CacheEntry]]:
        """List cached decisions, optionally filtered by search term."""
        cache = self._load_cache()
        results = []

        for key, data in cache.items():
            if search is None or search.lower() in key.lower():
                results.append((key, CacheEntry.from_dict(data)))

        # Sort by created_at descending
        results.sort(key=lambda x: x[1].created_at, reverse=True)
        return results

    def clear_cache(self, url: str | None = None) -> int:
        """Clear cache entries. Returns number of entries cleared."""
        if url:
            cache = self._load_cache()
            if url in cache:
                del cache[url]
                self._save_cache(cache)
                return 1
            return 0
        else:
            cache = self._load_cache()
            count = len(cache)
            self._save_cache({})
            return count

    # --- Override Log Operations ---

    def log_override_attempt(
        self,
        url: str,
        argument: str,
        granted: bool,
        reason: str,
    ) -> None:
        """Log an override attempt."""
        attempt = OverrideAttempt(
            url=url,
            argument=argument,
            granted=granted,
            reason=reason,
            created_at=self._now_iso(),
        )

        with open(self.overrides_file, "a") as f:
            f.write(json.dumps(attempt.to_dict()) + "\n")

    def list_overrides(self, limit: int = 50) -> list[OverrideAttempt]:
        """List recent override attempts."""
        if not self.overrides_file.exists():
            return []

        attempts = []
        with open(self.overrides_file) as f:
            for line in f:
                line = line.strip()
                if line:
                    data = json.loads(line)
                    attempts.append(OverrideAttempt(**data))

        # Return most recent first
        return list(reversed(attempts[-limit:]))

    def get_override_stats(self) -> dict:
        """Get statistics about override attempts."""
        attempts = self.list_overrides(limit=10000)

        if not attempts:
            return {
                "total": 0,
                "granted": 0,
                "denied": 0,
                "success_rate": 0.0,
                "most_overridden": [],
            }

        granted = sum(1 for a in attempts if a.granted)
        denied = len(attempts) - granted

        # Count URLs
        url_counts: dict[str, int] = {}
        for a in attempts:
            url_counts[a.url] = url_counts.get(a.url, 0) + 1

        most_overridden = sorted(
            url_counts.items(),
            key=lambda x: x[1],
            reverse=True,
        )[:10]

        return {
            "total": len(attempts),
            "granted": granted,
            "denied": denied,
            "success_rate": granted / len(attempts) if attempts else 0.0,
            "most_overridden": most_overridden,
        }


# Global storage instance
_storage: Storage | None = None


def get_storage() -> Storage:
    """Get the global storage instance."""
    global _storage
    if _storage is None:
        _storage = Storage()
    return _storage
