"""Poll independent metric groups and expose their individual availability."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import MempoolApiClient, MempoolApiError
from .const import (
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    GROUPS,
    LOGGER,
    UPDATE_TIMEOUT,
)
from .validation import InvalidData


class MempoolDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Keep a price outage independent of fees, block, and mining metrics."""

    def __init__(self, hass: HomeAssistant, client: MempoolApiClient, entry: ConfigEntry) -> None:
        """Initialize an entry-bound coordinator with independent group status."""
        interval = int(entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL))
        interval = max(60, min(interval, 3600))
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
        )
        self.client = client
        self.max_age = max(600, interval * 2)
        self.group_available = dict.fromkeys(GROUPS, False)
        self.last_success: dict[str, datetime] = {}
        self.group_errors: dict[str, str] = {}
        self._fetchers: dict[str, Callable[[], Awaitable[Any]]] = {
            "fees": client.async_get_fees,
            "mempool": client.async_get_mempool,
            "latest_block": client.async_get_latest_block,
            "difficulty_adjustment": client.async_get_difficulty_adjustment,
            "hashrate": client.async_get_hashrate,
            "reward_stats": client.async_get_reward_stats,
            "price": client.async_get_prices,
        }

    def is_group_available(self, group: str) -> bool:
        """Never label old or failed group data as current."""
        timestamp = self.last_success.get(group)
        return bool(
            self.last_update_success
            and self.group_available.get(group)
            and timestamp is not None
            and (dt_util.utcnow() - timestamp).total_seconds() <= self.max_age
        )

    async def _async_fetch_group(self, group: str) -> Any:
        """Bound each group, including two-request fallback and block lookups."""
        async with asyncio.timeout(UPDATE_TIMEOUT):
            return await self._fetchers[group]()

    async def _async_update_data(self) -> dict[str, Any]:
        """Publish successes while removing failed groups from current data."""
        contexts = set(self.async_contexts())
        groups = [group for group in GROUPS if not contexts or group in contexts]
        results = await asyncio.gather(
            *(self._async_fetch_group(group) for group in groups),
            return_exceptions=True,
        )
        data: dict[str, Any] = {}
        for group, result in zip(groups, results, strict=True):
            if isinstance(result, asyncio.CancelledError):
                raise result
            if isinstance(result, Exception):
                if group not in self.group_errors:
                    LOGGER.warning("Mempool %s data is unavailable", group)
                self.group_available[group] = False
                self.group_errors[group] = (
                    "invalid_data"
                    if isinstance(result, InvalidData)
                    else "cannot_connect"
                    if isinstance(result, (MempoolApiError, TimeoutError))
                    else "unexpected_error"
                )
            else:
                if group in self.group_errors:
                    LOGGER.info("Mempool %s data recovered", group)
                self.group_errors.pop(group, None)
                self.group_available[group] = True
                self.last_success[group] = dt_util.utcnow()
                data[group] = result
        for group in set(GROUPS) - set(groups):
            self.group_available[group] = False
        if not data:
            error = UpdateFailed("No valid Mempool data is currently available")
            error.retry_after = self.client.retry_after or None
            raise error from None
        return data
