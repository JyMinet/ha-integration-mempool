"""Bounded, asynchronous API client for a trusted Mempool instance."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import aiohttp

from .const import DEFAULT_UPDATE_INTERVAL, MAX_RESPONSE_BYTES, MAX_RETRY_AFTER, REQUEST_TIMEOUT
from .validation import (
    normalize_url,
    validate_backend,
    validate_block,
    validate_difficulty,
    validate_fees,
    validate_hashrate,
    validate_mempool,
    validate_prices,
    validate_rewards,
    validate_tip_hash,
)


class MempoolApiError(Exception):
    """A safe error containing no URL, credentials, or remote response text."""


class MempoolApiConnectionError(MempoolApiError):
    """The instance could not be reached within the request budget."""


class MempoolApiResponseError(MempoolApiError):
    """An HTTP error with a safe message and optional retry delay."""

    def __init__(self, status: int, *, retry_after: float | None = None) -> None:
        """Initialize an error without retaining request metadata."""
        super().__init__(f"Mempool API returned HTTP {status}")
        self.status = status
        self.retry_after = retry_after


@dataclass
class RateLimitState:
    """Keep host-wide throttling across config validation and entry reloads."""

    until: float = 0
    attempts: int = 0


def retry_delay(header: str | None, *, fallback: float = DEFAULT_UPDATE_INTERVAL) -> float:
    """Parse Retry-After seconds or HTTP dates and bound them to one day."""
    try:
        if header is None:
            return fallback
        if header.strip().isdigit():
            delay = float(header.strip())
        else:
            date = parsedate_to_datetime(header)
            if date.tzinfo is None:
                date = date.replace(tzinfo=UTC)
            delay = (date - datetime.now(UTC)).total_seconds()
        return max(1, min(delay, MAX_RETRY_AFTER))
    except (ValueError, TypeError, OverflowError):
        return fallback


class MempoolApiClient:
    """Get validated public metrics without following redirects or logging URLs."""

    def __init__(
        self,
        base_url: str,
        session: aiohttp.ClientSession,
        *,
        allow_http: bool = False,
        rate_limit: RateLimitState | None = None,
    ) -> None:
        """Initialize a client using Home Assistant's verified TLS session."""
        self._base_url = normalize_url(base_url, allow_http=allow_http)
        self._session = session
        self._precise_fees_supported = True
        self._rate_limit = rate_limit if rate_limit is not None else RateLimitState()

    @property
    def retry_after(self) -> float:
        """Return the remaining host-wide quiet period in seconds."""
        return max(0, self._rate_limit.until - time.monotonic())

    async def _get(self, path: str, *, plain: bool = False, limit: int = MAX_RESPONSE_BYTES) -> Any:
        """Read a bounded uncompressed response with an explicit timeout."""
        if delay := self.retry_after:
            raise MempoolApiResponseError(429, retry_after=delay)
        try:
            async with self._session.get(
                f"{self._base_url}{path}",
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT, connect=5, sock_read=5),
                allow_redirects=False,
                auto_decompress=False,
                headers={"Accept-Encoding": "identity"},
            ) as response:
                if response.status == 429:
                    self._rate_limit.attempts = min(self._rate_limit.attempts + 1, 8)
                    fallback = min(
                        DEFAULT_UPDATE_INTERVAL * 2 ** (self._rate_limit.attempts - 1), 3600
                    )
                    delay = retry_delay(response.headers.get("Retry-After"), fallback=fallback)
                    self._rate_limit.until = max(self._rate_limit.until, time.monotonic() + delay)
                    raise MempoolApiResponseError(429, retry_after=self.retry_after)
                if not 200 <= response.status < 300:
                    raise MempoolApiResponseError(response.status)
                if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                    raise MempoolApiError("Encoded response rejected to enforce the size limit")
                if response.content_length is not None and response.content_length > limit:
                    raise MempoolApiError("API response exceeds its size limit")
                body = bytearray()
                async for chunk in response.content.iter_chunked(16384):
                    if len(body) + len(chunk) > limit:
                        raise MempoolApiError("API response exceeds its size limit")
                    body.extend(chunk)
                if not self.retry_after:
                    self._rate_limit.attempts = 0
                if plain:
                    return body.decode("ascii")
                if response.content_type != "application/json":
                    raise MempoolApiError("Expected a JSON response")
                return json.loads(body)
        except (aiohttp.ClientError, TimeoutError):
            raise MempoolApiConnectionError("Cannot reach the Mempool API") from None
        except (ValueError, UnicodeError):
            raise MempoolApiError("Invalid API response encoding") from None

    async def async_get_backend_info(self) -> dict[str, str]:
        """Validate backend identity before creating a configuration."""
        return validate_backend(await self._get("/api/v1/backend-info", limit=8192))

    async def async_get_fees(self) -> dict[str, float | int]:
        """Use precise fees with remembered, 404-only fallback."""
        if self._precise_fees_supported:
            try:
                return validate_fees(await self._get("/api/v1/fees/precise", limit=8192))
            except MempoolApiResponseError as error:
                if error.status != 404:
                    raise
                self._precise_fees_supported = False
        return validate_fees(await self._get("/api/v1/fees/recommended", limit=8192))

    async def async_get_mempool(self) -> dict[str, int]:
        """Get a bounded mempool summary."""
        return validate_mempool(await self._get("/api/mempool"))

    async def async_get_latest_block(self) -> dict[str, Any]:
        """Validate the hash before fetching the corresponding block."""
        block_hash = validate_tip_hash(
            await self._get("/api/blocks/tip/hash", plain=True, limit=128)
        )
        return validate_block(await self._get(f"/api/v1/block/{block_hash}"))

    async def async_get_difficulty_adjustment(self) -> dict[str, float | int]:
        """Get validated difficulty estimates."""
        return validate_difficulty(await self._get("/api/v1/difficulty-adjustment"))

    async def async_get_hashrate(self) -> dict[str, float | int]:
        """Use a short history window while retaining current figures."""
        return validate_hashrate(await self._get("/api/v1/mining/hashrate/24h"))

    async def async_get_reward_stats(self) -> dict[str, int]:
        """Get validated reward statistics for the last 144 blocks."""
        return validate_rewards(await self._get("/api/v1/mining/reward-stats/144"))

    async def async_get_prices(self) -> dict[str, float | int]:
        """Get only the supported currency values."""
        return validate_prices(await self._get("/api/v1/prices", limit=16384))
