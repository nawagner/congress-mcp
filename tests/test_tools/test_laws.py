"""Tests for law tools: validates list enrichment against the live API.

These tests hit the live Congress.gov API via FastMCP's Client transport.
Requires CONGRESS_API_KEY environment variable (set in env or .env file).
"""

import json
import os
from pathlib import Path

import pytest
from fastmcp import FastMCP
from fastmcp.client import Client

from congress_mcp.config import Config
from congress_mcp.tools.laws import register_law_tools

# Load .env file if present
_env_path = Path(__file__).parent.parent.parent / ".env"
if _env_path.exists():
    for line in _env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())

CONGRESS = 118

# Fields only present in the bill detail response, not in /law list items.
# (policyArea is left out: Congress.gov assigns it later, so a new law may lack it.)
ENRICHED_FIELDS = ("introducedDate", "sponsors", "textVersions", "actions")

needs_api_key = pytest.mark.skipif(
    not os.environ.get("CONGRESS_API_KEY"),
    reason="CONGRESS_API_KEY not set",
)


def parse_result(result) -> dict:
    """Parse CallToolResult.data, handling both str and dict."""
    data = result.data
    return json.loads(data) if isinstance(data, str) else data


def assert_enriched(data: dict, expected_law_type: str | None = None) -> None:
    """Assert every returned law item carries the bill detail fields."""
    assert "_warnings" not in data, data.get("_warnings")
    bills = data["bills"]
    assert len(bills) > 0
    for bill in bills:
        assert bill["laws"], f"missing nested laws entry: {bill}"
        if expected_law_type:
            assert bill["laws"][0]["type"] == expected_law_type
        # list items have only a short date ("2024-09-30"); detail has a timestamp
        assert "T" in bill["updateDate"], f"updateDate not from detail: {bill}"
        missing = [f for f in ENRICHED_FIELDS if f not in bill]
        assert not missing, f"bill {bill['type']} {bill['number']} not enriched: {missing}"


@pytest.fixture
async def client():
    config = Config.from_env()
    mcp = FastMCP(name="test-laws")
    register_law_tools(mcp, config)
    async with Client(transport=mcp) as c:
        yield c


@needs_api_key
async def test_list_laws_enriches_items(client: Client):
    """list_laws returns items under 'bills' merged with bill detail data."""
    result = await client.call_tool("list_laws", {"congress": CONGRESS, "limit": 5})
    data = parse_result(result)
    assert "laws" not in data
    assert len(data["bills"]) == 5
    assert_enriched(data)


@needs_api_key
async def test_list_laws_by_type_public_enriches_items(client: Client):
    """list_laws_by_type (pub) returns enriched public laws."""
    result = await client.call_tool(
        "list_laws_by_type", {"congress": CONGRESS, "law_type": "pub", "limit": 3}
    )
    assert_enriched(parse_result(result), expected_law_type="Public Law")


@needs_api_key
async def test_list_laws_by_type_private_enriches_items(client: Client):
    """list_laws_by_type (priv) returns enriched private laws (117th has some)."""
    result = await client.call_tool(
        "list_laws_by_type", {"congress": 117, "law_type": "priv", "limit": 2}
    )
    assert_enriched(parse_result(result), expected_law_type="Private Law")


@needs_api_key
async def test_get_law_returns_bill(client: Client):
    """get_law returns the originating bill under 'bill' with its law entry."""
    result = await client.call_tool(
        "get_law", {"congress": CONGRESS, "law_type": "pub", "law_number": 90}
    )
    data = parse_result(result)
    bill = data["bill"]
    assert {"number": "118-90", "type": "Public Law"} in bill["laws"]
    assert bill["type"] == "S"
    assert bill["number"] == "3764"


@needs_api_key
async def test_list_laws_enriches_past_concurrency_limit(client: Client):
    """Items beyond max_concurrent (25) are enriched too, not silently skipped (#19)."""
    result = await client.call_tool("list_laws", {"congress": CONGRESS, "limit": 30})
    data = parse_result(result)
    assert len(data["bills"]) == 30
    assert_enriched(data)
