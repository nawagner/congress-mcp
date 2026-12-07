"""Congress.gov MCP Server entry point."""

import logging
import sys

# Configure logging to stderr (required for MCP servers using stdio transport)
logging.basicConfig(
    stream=sys.stderr,
    level=logging.INFO,
    format="%(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("congress-mcp")

from congress_mcp.app import create_server
from congress_mcp.config import Config

# Initialize configuration from environment and create the server
config = Config.from_env()
mcp = create_server(config)


def main() -> None:
    """Run the MCP server."""
    logger.info("Starting Congress.gov MCP server")
    mcp.run()


if __name__ == "__main__":
    main()
