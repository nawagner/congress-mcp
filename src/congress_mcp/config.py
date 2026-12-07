"""Configuration management for Congress MCP server."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Server configuration loaded from environment variables."""

    api_key: str
    base_url: str = "https://api.congress.gov/v3"
    default_limit: int = 20
    max_limit: int = 250
    timeout: float = 30.0
    max_retries: int = 3
    retry_base_delay: float = 1.0

    def get_api_key(self) -> str:
        """Return the API key, falling back to the environment at call time.

        On Cloudflare Workers the server is built before any secrets are
        available (at deploy time, for the memory snapshot), so the key is
        left empty there and read from ``CONGRESS_API_KEY`` per request.
        """
        api_key = self.api_key or os.environ.get("CONGRESS_API_KEY", "")
        if not api_key:
            raise ValueError(
                "CONGRESS_API_KEY environment variable is required. "
                "Get your API key at https://api.congress.gov/sign-up/"
            )
        return api_key

    @classmethod
    def from_env(cls, require_api_key: bool = True) -> "Config":
        """Load configuration from environment variables.

        Required:
            CONGRESS_API_KEY: Your Congress.gov API key

        Optional:
            CONGRESS_API_BASE_URL: API base URL (default: https://api.congress.gov/v3)
            CONGRESS_DEFAULT_LIMIT: Default pagination limit (default: 20)
            CONGRESS_MAX_LIMIT: Maximum pagination limit (default: 250)
            CONGRESS_TIMEOUT: Request timeout in seconds (default: 30.0)
            CONGRESS_MAX_RETRIES: Max retry attempts on 429 rate limit (default: 3)
            CONGRESS_RETRY_BASE_DELAY: Base delay in seconds for exponential backoff (default: 1.0)

        Args:
            require_api_key: If False, allow CONGRESS_API_KEY to be unset now;
                it is then read from the environment on each request.

        Raises:
            ValueError: If CONGRESS_API_KEY is not set and require_api_key is True.
        """
        api_key = os.environ.get("CONGRESS_API_KEY", "")
        if not api_key and require_api_key:
            raise ValueError(
                "CONGRESS_API_KEY environment variable is required. "
                "Get your API key at https://api.congress.gov/sign-up/"
            )

        return cls(
            api_key=api_key,
            base_url=os.environ.get("CONGRESS_API_BASE_URL", cls.base_url),
            default_limit=int(os.environ.get("CONGRESS_DEFAULT_LIMIT", str(cls.default_limit))),
            max_limit=int(os.environ.get("CONGRESS_MAX_LIMIT", str(cls.max_limit))),
            timeout=float(os.environ.get("CONGRESS_TIMEOUT", str(cls.timeout))),
            max_retries=int(os.environ.get("CONGRESS_MAX_RETRIES", str(cls.max_retries))),
            retry_base_delay=float(os.environ.get("CONGRESS_RETRY_BASE_DELAY", str(cls.retry_base_delay))),
        )
