"""mitmproxy addon for neolobe content filtering."""

import asyncio
import logging
from urllib.parse import parse_qs, unquote, urlparse

from mitmproxy import http, ctx

from .block_page import (
    generate_block_page,
    generate_override_form,
    generate_override_granted,
    generate_override_denied,
)
from .override import get_override_handler
from .router import get_router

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

    def _handle_neolobe_request(self, flow: http.HTTPFlow) -> None:
        """Handle requests to neolobe.local control interface."""
        path = flow.request.path
        method = flow.request.method

        if path.startswith("/override") and method == "GET":
            self._handle_override_form(flow)
        elif path == "/override/submit" and method == "POST":
            self._handle_override_submit(flow)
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

    def _handle_override_submit(self, flow: http.HTTPFlow) -> None:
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

        # Process override asynchronously
        async def process():
            result = await self.override_handler.process_override(
                url=url,
                argument=argument,
                original_block_reason=reason,
            )
            return result

        # Run async in event loop
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We're already in an async context
                future = asyncio.ensure_future(process())
                # This is a blocking call but necessary for mitmproxy sync hooks
                result = asyncio.get_event_loop().run_until_complete(future)
            else:
                result = loop.run_until_complete(process())
        except RuntimeError:
            # No event loop, create one
            result = asyncio.run(process())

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

    def request(self, flow: http.HTTPFlow) -> None:
        """Handle incoming requests."""
        # Handle neolobe control interface
        if self._is_neolobe_request(flow):
            self._handle_neolobe_request(flow)
            return

        # Skip non-HTTP requests
        if not flow.request.pretty_url.startswith(("http://", "https://")):
            return

        # Route the request
        url = flow.request.pretty_url

        async def route():
            return await self.router.route(url)

        # Run async routing
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                future = asyncio.ensure_future(route())
                decision = asyncio.get_event_loop().run_until_complete(future)
            else:
                decision = loop.run_until_complete(route())
        except RuntimeError:
            decision = asyncio.run(route())

        if decision.action == "block":
            logger.info(f"BLOCKED: {url} - {decision.reason}")
            self._block_request(flow, decision.reason, decision.appealable)
        else:
            logger.debug(f"ALLOWED: {url} - {decision.reason}")


# Addon instance for mitmproxy
addons = [NeolobeAddon()]
