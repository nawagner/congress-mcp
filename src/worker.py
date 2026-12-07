"""Cloudflare Workers entry point for the Congress.gov MCP server.

Serves the MCP Streamable HTTP transport at ``/mcp`` in stateless JSON mode,
so every request is self-contained and no session state is kept between
Worker invocations.

The server is built at import time so Cloudflare's deploy-time memory snapshot
captures all imports and tool registration. The Congress.gov API key is a
Worker secret, which is not available at that point, so it is copied into
``os.environ`` on each request instead.
"""

import sys
import types

# Workers forbid randomness during startup, because values drawn then are baked
# into the memory snapshot and repeat across instances. `rich` (imported by
# FastMCP and httpx) seeds a cosmetic style-ID counter with one
# `random.getrandbits()` call when `rich.style` is imported. Serve that single
# import a stand-in `random` module with a fixed getrandbits, then restore the
# real one. This must run before anything else imports `rich`.
_real_random = sys.modules.get("random")
_stub_random = types.ModuleType("random")
_stub_random.getrandbits = lambda k: 0  # type: ignore[attr-defined]
sys.modules["random"] = _stub_random
try:
    import rich.style  # noqa: F401
finally:
    if _real_random is not None:
        sys.modules["random"] = _real_random
    else:
        del sys.modules["random"]

import asyncio  # noqa: E402
import os  # noqa: E402

import httpx  # noqa: E402
from workers import WorkerEntrypoint, asgi, fetch  # noqa: E402

from congress_mcp.app import create_server  # noqa: E402
from congress_mcp.client import set_transport_factory  # noqa: E402
from congress_mcp.config import Config  # noqa: E402


class WorkersFetchTransport(httpx.AsyncBaseTransport):
    """httpx transport that sends requests through the Workers fetch() API.

    Pyodide has no sockets or SSL, so httpx's default transport cannot reach
    api.congress.gov from a Worker.
    """

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = await request.aread()
        timeout = request.extensions.get("timeout", {}).get("read")
        response = await asyncio.wait_for(
            fetch(
                str(request.url),
                method=request.method,
                headers=dict(request.headers),
                body=body or None,
            ),
            timeout=timeout,
        )
        # fetch() has already decompressed the body, so drop the headers that
        # would make httpx decode it a second time.
        headers = [
            (name, value)
            for name, value in response.headers.items()
            if name.lower() not in ("content-encoding", "content-length")
        ]
        return httpx.Response(
            status_code=response.status,
            headers=headers,
            content=await response.bytes(),
            request=request,
        )


set_transport_factory(WorkersFetchTransport)

config = Config.from_env(require_api_key=False)
mcp = create_server(config)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        api_key = getattr(self.env, "CONGRESS_API_KEY", None)
        if api_key:
            os.environ["CONGRESS_API_KEY"] = str(api_key)
        # The ASGI adapter runs the app's lifespan once per request, and an
        # MCP session manager can only be started once, so build a fresh
        # (cheap) HTTP app per request around the shared, pre-built server.
        app = mcp.http_app(path="/mcp", stateless_http=True, json_response=True)
        return await asgi.fetch(app, request, self.env, self.ctx)
