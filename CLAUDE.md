# Congress MCP Server

## Project Overview

MCP server providing access to U.S. Congress data via the [Congress.gov API v3](https://api.congress.gov/). Built with FastMCP and Pydantic.

## Tech Stack

- **Framework**: FastMCP >= 2.0.0 — [Docs](https://gofastmcp.com), [LLM reference](https://gofastmcp.com/llms.txt)
- **Validation**: Pydantic >= 2.0.0
- **HTTP Client**: httpx >= 0.27.0
- **Python**: 3.12+
- **Package Manager**: uv

## Key Directories

- `src/congress_mcp/` — Main source
  - `server.py` — Entry point for local/stdio and FastMCP hosting; builds the server from env config
  - `app.py` — `create_server(config)` factory shared by `server.py` and the Cloudflare Worker
  - `client.py` — HTTP client with auth, pagination, and concurrent enrichment
  - `types/enums.py` — 7 enum types (BillType, Chamber, AmendmentType, etc.)
  - `tools/` — 18 modules, ~90 tool endpoints
  - `exceptions.py` — Custom exception hierarchy
- `src/worker.py` — Cloudflare Python Worker entry point (see `wrangler.jsonc`). Serves stateless
  Streamable HTTP at `/mcp`. It routes httpx through the Workers `fetch()` API and reads the API key
  from the `CONGRESS_API_KEY` secret on each request.
- `tests/` — pytest test suite

## Common Commands

```bash
uv run pytest tests/              # Run all tests
uv run pytest tests/ -v           # Verbose test output
uv run python -m congress_mcp     # Start the MCP server
uv run --group worker pywrangler dev     # Run the Cloudflare Worker locally
uv run --group worker pywrangler deploy  # Deploy the Cloudflare Worker
```

## Cloudflare Workers Constraints

- Code runs in Pyodide: no sockets or threads. Outbound HTTP must go through `CongressClient`, which uses the `fetch()` transport installed by `src/worker.py`.
- Avoid randomness at import time (module top level). Workers reject it during startup because of the deploy-time memory snapshot.
- New dependencies must be pure Python or available in Pyodide.

## FastMCP Patterns

- Tools use `@mcp.tool()` decorator with `Annotated[Type, Field(description=...)]`
- `ToolError` from `fastmcp.exceptions` controls error messages sent to LLM clients
- Middleware via `mcp.add_middleware()` can intercept tool calls with `on_call_tool`
- Enums: clients send values (`"hr"`), not names (`"HR"`); functions receive enum members

## Testing

- **Never use mocks.** All tests hit the live Congress.gov API via FastMCP's Client transport.
- Test pattern: create a `FastMCP` instance, register tools, use `Client(transport=mcp)` for in-process testing.
- Tests require `CONGRESS_API_KEY` environment variable (loaded from `.env` file).

## MCP Best Practices

When improving this server, use the [MCP builder skill](https://github.com/anthropics/skills/tree/main/skills/mcp-builder) for guidance on tool design, annotations, error handling, and testing.
