"""Provide bounded diagnostics without URLs, response data, or exception text."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .const import CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
from .data import MempoolConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MempoolConfigEntry
) -> dict[str, Any]:
    """Return group status without exposing instance identity or secrets."""
    runtime = getattr(entry, "runtime_data", None)
    result: dict[str, Any] = {
        "update_interval": entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        "loaded": runtime is not None,
    }
    if runtime is not None:
        coordinator = runtime.coordinator
        result.update(
            {
                "available": {
                    group: coordinator.is_group_available(group)
                    for group in coordinator.group_available
                },
                "last_success": {
                    group: date.isoformat() for group, date in coordinator.last_success.items()
                },
                "errors": dict(coordinator.group_errors),
                "retry_after": round(runtime.client.retry_after),
            }
        )
    return result
