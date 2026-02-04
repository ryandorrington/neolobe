"""Standalone mitmproxy addon for neolobe content filtering."""

import logging
from urllib.parse import parse_qs, unquote, urlparse

from mitmproxy import http, ctx

# Import neolobe modules using absolute imports
from src.block_page import (
    generate_block_page,
    generate_override_form,
    generate_override_granted,
    generate_override_denied,
)
from src.override import get_override_handler
from src.router import get_router

logger = logging.getLogger("neolobe")


class NeolobeAddon:
    """mitmproxy addon that filters web content based on productivity."""

    NEOLOBE_HOST = "neolobe.local"

    def __init__(self):
        self.router = get_router()
        self.override_handler = get_override_handler()
        # Cache for pending decisions (to avoid blocking on async in request hook)
        self._decision_cache: dict[str, tuple[str, str, bool]] = {}

    def _is_neolobe_request(self, flow: http.HTTPFlow) -> bool:
        """Check if this is a request to the neolobe control interface."""
        return flow.request.pretty_host == self.NEOLOBE_HOST

    async def _handle_neolobe_request(self, flow: http.HTTPFlow) -> None:
        """Handle requests to neolobe.local control interface."""
        path = flow.request.path
        method = flow.request.method

        if path.startswith("/override") and method == "GET":
            self._handle_override_form(flow)
        elif path == "/override/submit" and method == "POST":
            await self._handle_override_submit(flow)
        else:
            # Unknown neolobe endpoint
            flow.response = http.Response.make(
                404,
                b"Not Found",
                {"Content-Type": "text/plain"},
            )

    def _handle_override_form(self, flow: http.HTTPFlow) -> None:
        """Show the override request form."""
        parsed = urlparse(flow.request.url)
        params = parse_qs(parsed.query)

        url = params.get("url", [""])[0]
        url = unquote(url)

        if not url:
            flow.response = http.Response.make(
                400,
                b"Missing url parameter",
                {"Content-Type": "text/plain"},
            )
            return

        # Get the cached block reason if available
        reason = self._decision_cache.get(url, (None, "Content was blocked", True))[1]

        html = generate_override_form(url, reason)
        flow.response = http.Response.make(
            200,
            html.encode(),
            {"Content-Type": "text/html; charset=utf-8"},
        )

    async def _handle_override_submit(self, flow: http.HTTPFlow) -> None:
        """Handle override form submission."""
        # Parse form data
        content = flow.request.get_text()
        params = parse_qs(content)

        url = params.get("url", [""])[0]
        argument = params.get("argument", [""])[0]
        reason = params.get("reason", ["Content was blocked"])[0]

        if not url or not argument:
            flow.response = http.Response.make(
                400,
                b"Missing required parameters",
                {"Content-Type": "text/plain"},
            )
            return

        result = await self.override_handler.process_override(
            url=url,
            argument=argument,
            original_block_reason=reason,
        )

        if result.granted:
            # Clear from decision cache
            if url in self._decision_cache:
                del self._decision_cache[url]

            html = generate_override_granted(url, result.reason)
            flow.response = http.Response.make(
                200,
                html.encode(),
                {"Content-Type": "text/html; charset=utf-8"},
            )
        else:
            html = generate_override_denied(url, result.reason)
            flow.response = http.Response.make(
                200,
                html.encode(),
                {"Content-Type": "text/html; charset=utf-8"},
            )

    def _block_request(
        self,
        flow: http.HTTPFlow,
        reason: str,
        appealable: bool = True,
    ) -> None:
        """Block a request with a block page."""
        url = flow.request.pretty_url

        # Cache the decision for the override form
        self._decision_cache[url] = ("block", reason, appealable)

        html = generate_block_page(url, reason, appealable)
        flow.response = http.Response.make(
            403,
            html.encode(),
            {"Content-Type": "text/html; charset=utf-8"},
        )

    # Static asset destinations that should never be classified
    STATIC_FETCH_DESTS = {"script", "style", "image", "font", "manifest",
                          "worker", "sharedworker", "serviceworker"}

    def _is_static_asset(self, flow: http.HTTPFlow) -> bool:
        """Check if this is a static asset request that should skip classification."""
        dest = flow.request.headers.get("Sec-Fetch-Dest", "")
        return dest in self.STATIC_FETCH_DESTS

    async def _is_referer_content_blocked(self, flow: http.HTTPFlow) -> bool:
        """Check if the referring page's content is blocked.

        For SPA sites (YouTube, Twitter, etc.), sub-resource requests carry
        a Referer header pointing to the current page. We use this to enforce
        content-level blocking even when the user navigates within the SPA.
        """
        referer = flow.request.headers.get("Referer", "")
        if not referer:
            return False

        # Only check for domains with content-specific extractors
        extractor = self.router._get_extractor(referer)
        if not extractor:
            return False

        # Only act if we can extract a content-specific key (e.g. video ID)
        cache_key = extractor.get_cache_key(referer)
        if not cache_key:
            return False

        # Check cache first to avoid redundant LLM calls
        cached = self.router.storage.get_cached_decision(cache_key)
        if cached:
            return cached.decision == "block"

        # Not yet classified — classify the referer URL now
        decision = await self.router.route(referer)
        return decision.action == "block"

    async def request(self, flow: http.HTTPFlow) -> None:
        """Handle incoming requests."""
        # Handle neolobe control interface
        if self._is_neolobe_request(flow):
            await self._handle_neolobe_request(flow)
            return

        # Skip non-HTTP requests
        if not flow.request.pretty_url.startswith(("http://", "https://")):
            return

        url = flow.request.pretty_url

        # Static assets (JS, CSS, images, fonts) skip classification entirely.
        # Only block if the domain is explicitly blocklisted.
        if self._is_static_asset(flow):
            config = self.router.storage.load_config()
            blocklist = config.blocklist
            if self.router._check_domain_list(url, blocklist.get("domains", [])):
                self._block_request(flow, "Domain in blocklist", appealable=False)
            elif self.router._check_path_blocklist(url, blocklist.get("paths", [])):
                self._block_request(flow, "Path in blocklist", appealable=False)
            return

        # For non-navigate requests (XHR/fetch), check the Referer header.
        # This catches SPA navigations where the URL changes via History API
        # but no navigate request is made (e.g. clicking videos within YouTube).
        mode = flow.request.headers.get("Sec-Fetch-Mode", "")
        if mode not in ("navigate", ""):
            if await self._is_referer_content_blocked(flow):
                self._block_request(flow, "Content on this page is blocked")
                return

        # Navigate requests and uncaught sub-resources go through the full pipeline
        decision = await self.router.route(url)

        if decision.action == "block":
            logger.info(f"BLOCKED: {url} - {decision.reason}")
            self._block_request(flow, decision.reason, decision.appealable)
        else:
            logger.debug(f"ALLOWED: {url} - {decision.reason}")


# Addon instance for mitmproxy
addons = [NeolobeAddon()]