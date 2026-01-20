"""neolobe CLI - Command-line interface for managing neolobe."""

import asyncio
import os
import signal
import subprocess
import sys
from pathlib import Path

import click

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage import get_storage
from src.override import get_override_handler


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """neolobe - AI-powered productivity filter proxy."""
    pass


# --- Allow Commands ---

@cli.group()
def allow():
    """Manage the allowlist."""
    pass


@allow.command("add")
@click.option("--domain", "-d", help="Domain to allow (e.g., github.com)")
@click.option("--path", "-p", help="Path to allow (e.g., facebook.com/marketplace)")
@click.option("--youtube-channel", "-y", help="YouTube channel to allow (e.g., @AndrejKarpathy)")
@click.option("--twitter-user", "-t", help="Twitter user to allow (e.g., karpathy)")
def allow_add(domain, path, youtube_channel, twitter_user):
    """Add an entry to the allowlist."""
    if not any([domain, path, youtube_channel, twitter_user]):
        click.echo("Error: Must specify at least one of --domain, --path, --youtube-channel, or --twitter-user")
        return

    storage = get_storage()
    storage.add_to_allowlist(
        domain=domain,
        path=path,
        youtube_channel=youtube_channel,
        twitter_user=twitter_user,
    )

    added = []
    if domain:
        added.append(f"domain: {domain}")
    if path:
        added.append(f"path: {path}")
    if youtube_channel:
        added.append(f"youtube channel: {youtube_channel}")
    if twitter_user:
        added.append(f"twitter user: {twitter_user}")

    click.echo(f"Added to allowlist: {', '.join(added)}")


@allow.command("list")
def allow_list():
    """List all allowlist entries."""
    storage = get_storage()
    config = storage.load_config()
    allowlist = config.allowlist

    click.echo("Allowlist:")
    click.echo()

    if allowlist.get("domains"):
        click.echo("  Domains:")
        for d in allowlist["domains"]:
            click.echo(f"    - {d}")

    if allowlist.get("paths"):
        click.echo("  Paths:")
        for p in allowlist["paths"]:
            click.echo(f"    - {p}")

    if allowlist.get("youtube_channels"):
        click.echo("  YouTube Channels:")
        for c in allowlist["youtube_channels"]:
            click.echo(f"    - {c}")

    if allowlist.get("twitter_users"):
        click.echo("  Twitter Users:")
        for u in allowlist["twitter_users"]:
            click.echo(f"    - {u}")


@allow.command("remove")
@click.argument("pattern")
def allow_remove(pattern):
    """Remove an entry from the allowlist."""
    storage = get_storage()
    if storage.remove_from_allowlist(pattern):
        click.echo(f"Removed from allowlist: {pattern}")
    else:
        click.echo(f"Not found in allowlist: {pattern}")


# --- Block Commands ---

@cli.group()
def block():
    """Manage the blocklist."""
    pass


@block.command("add")
@click.option("--domain", "-d", help="Domain to block (e.g., tiktok.com)")
@click.option("--path", "-p", help="Path to block (e.g., facebook.com/watch)")
def block_add(domain, path):
    """Add an entry to the blocklist."""
    if not any([domain, path]):
        click.echo("Error: Must specify at least one of --domain or --path")
        return

    storage = get_storage()
    storage.add_to_blocklist(domain=domain, path=path)

    added = []
    if domain:
        added.append(f"domain: {domain}")
    if path:
        added.append(f"path: {path}")

    click.echo(f"Added to blocklist: {', '.join(added)}")


@block.command("list")
def block_list():
    """List all blocklist entries."""
    storage = get_storage()
    config = storage.load_config()
    blocklist = config.blocklist

    click.echo("Blocklist:")
    click.echo()

    if blocklist.get("domains"):
        click.echo("  Domains:")
        for d in blocklist["domains"]:
            click.echo(f"    - {d}")

    if blocklist.get("paths"):
        click.echo("  Paths:")
        for p in blocklist["paths"]:
            click.echo(f"    - {p}")


@block.command("remove")
@click.argument("pattern")
def block_remove(pattern):
    """Remove an entry from the blocklist."""
    storage = get_storage()
    if storage.remove_from_blocklist(pattern):
        click.echo(f"Removed from blocklist: {pattern}")
    else:
        click.echo(f"Not found in blocklist: {pattern}")


# --- Cache Commands ---

@cli.group()
def cache():
    """Manage the LLM decision cache."""
    pass


@cache.command("list")
@click.option("--limit", "-n", default=20, help="Number of entries to show")
def cache_list(limit):
    """List recent cached decisions."""
    storage = get_storage()
    entries = storage.list_cache()[:limit]

    if not entries:
        click.echo("Cache is empty")
        return

    click.echo("Cached decisions:")
    click.echo()

    for key, entry in entries:
        status = "✓" if entry.decision == "allow" else "✗"
        source = f"[{entry.source}]"
        click.echo(f"  {status} {key}")
        click.echo(f"      {source} {entry.reason}")
        click.echo()


@cache.command("search")
@click.argument("query")
def cache_search(query):
    """Search cached decisions."""
    storage = get_storage()
    entries = storage.list_cache(search=query)

    if not entries:
        click.echo(f"No cache entries matching: {query}")
        return

    click.echo(f"Cache entries matching '{query}':")
    click.echo()

    for key, entry in entries:
        status = "✓" if entry.decision == "allow" else "✗"
        click.echo(f"  {status} {key}")
        click.echo(f"      {entry.reason}")
        click.echo()


@cache.command("clear")
@click.option("--url", "-u", help="Clear specific URL from cache")
@click.confirmation_option(prompt="Are you sure you want to clear the cache?")
def cache_clear(url):
    """Clear cached decisions."""
    storage = get_storage()
    count = storage.clear_cache(url)

    if url:
        if count:
            click.echo(f"Cleared cache entry for: {url}")
        else:
            click.echo(f"No cache entry found for: {url}")
    else:
        click.echo(f"Cleared {count} cache entries")


# --- Override Commands ---

@cli.command("override")
@click.argument("url")
def override_request(url):
    """Request an override for a blocked URL."""
    click.echo(f"Requesting override for: {url}")
    click.echo()

    # Get the original block reason from cache if available
    storage = get_storage()

    # Prompt for argument
    click.echo("Enter your argument for why this content should be allowed.")
    click.echo("Minimum 50 characters. Press Ctrl+D when done.")
    click.echo()

    argument = click.get_text_stream("stdin").read().strip()

    if len(argument) < 50:
        click.echo(f"Error: Argument must be at least 50 characters (got {len(argument)})")
        return

    click.echo()
    click.echo("Evaluating your argument...")

    # Process the override
    handler = get_override_handler()

    async def process():
        return await handler.process_override(
            url=url,
            argument=argument,
            original_block_reason="Content was blocked",
        )

    result = asyncio.run(process())

    click.echo()
    if result.granted:
        click.echo("✓ Override GRANTED")
        click.echo(f"  {result.reason}")
        click.echo()
        click.echo("This URL is now allowed and cached.")
    else:
        click.echo("✗ Override DENIED")
        click.echo(f"  {result.reason}")


# --- Overrides Log Commands ---

@cli.group()
def overrides():
    """View override attempt history."""
    pass


@overrides.command("list")
@click.option("--limit", "-n", default=20, help="Number of entries to show")
def overrides_list(limit):
    """List recent override attempts."""
    storage = get_storage()
    attempts = storage.list_overrides(limit)

    if not attempts:
        click.echo("No override attempts recorded")
        return

    click.echo("Recent override attempts:")
    click.echo()

    for attempt in attempts:
        status = "✓ GRANTED" if attempt.granted else "✗ DENIED"
        click.echo(f"  {status}: {attempt.url}")
        click.echo(f"      Argument: {attempt.argument[:50]}...")
        click.echo(f"      Result: {attempt.reason}")
        click.echo(f"      Time: {attempt.created_at}")
        click.echo()


@overrides.command("stats")
def overrides_stats():
    """Show override statistics."""
    storage = get_storage()
    stats = storage.get_override_stats()

    click.echo("Override Statistics:")
    click.echo()
    click.echo(f"  Total attempts: {stats['total']}")
    click.echo(f"  Granted: {stats['granted']}")
    click.echo(f"  Denied: {stats['denied']}")
    click.echo(f"  Success rate: {stats['success_rate']:.1%}")
    click.echo()

    if stats["most_overridden"]:
        click.echo("  Most overridden URLs:")
        for url, count in stats["most_overridden"]:
            click.echo(f"    {count}x {url}")


# --- Service Control Commands ---

@cli.command()
def start():
    """Start the neolobe proxy."""
    addon_path = Path(__file__).parent.parent / "src" / "addon.py"

    click.echo("Starting neolobe proxy on port 8080...")
    click.echo("Press Ctrl+C to stop")
    click.echo()

    try:
        subprocess.run(
            ["mitmproxy", "-s", str(addon_path), "--mode", "regular@8080"],
            check=True,
        )
    except FileNotFoundError:
        click.echo("Error: mitmproxy not found. Please install it:")
        click.echo("  brew install mitmproxy  # macOS")
        click.echo("  pip install mitmproxy   # or via pip")
    except KeyboardInterrupt:
        click.echo("\nStopping neolobe proxy...")


@cli.command()
def stop():
    """Stop the neolobe proxy."""
    click.echo("Stopping neolobe proxy...")

    # Find and kill mitmproxy processes
    try:
        result = subprocess.run(
            ["pkill", "-f", "mitmproxy.*addon.py"],
            capture_output=True,
        )
        if result.returncode == 0:
            click.echo("Proxy stopped")
        else:
            click.echo("No running proxy found")
    except Exception as e:
        click.echo(f"Error stopping proxy: {e}")


@cli.command()
def status():
    """Check if the proxy is running."""
    try:
        result = subprocess.run(
            ["pgrep", "-f", "mitmproxy.*addon.py"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            pids = result.stdout.strip().split("\n")
            click.echo(f"neolobe proxy is running (PID: {', '.join(pids)})")
        else:
            click.echo("neolobe proxy is not running")
    except Exception as e:
        click.echo(f"Error checking status: {e}")


@cli.command()
@click.option("--follow", "-f", is_flag=True, help="Follow log output")
def logs(follow):
    """View proxy logs."""
    # mitmproxy logs to stderr by default
    # This is a placeholder - in production you might want to configure
    # mitmproxy to log to a file
    click.echo("Logs are printed to the terminal when running 'neolobe start'")
    click.echo("For persistent logs, redirect output: neolobe start 2>&1 | tee neolobe.log")


# --- Config Commands ---

@cli.command()
def config():
    """Show config file location and contents."""
    storage = get_storage()
    config = storage.load_config()

    click.echo(f"Config file: {storage.config_file}")
    click.echo()
    click.echo("Current configuration:")
    click.echo()

    import yaml
    click.echo(yaml.dump(config.to_dict(), default_flow_style=False))


if __name__ == "__main__":
    cli()
