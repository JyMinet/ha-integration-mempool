"""Mempool.space integration for Home Assistant."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError

from .client import get_client
from .const import CONF_ALLOW_HTTP, CONF_BASE_URL, CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
from .coordinator import MempoolDataUpdateCoordinator
from .data import MempoolConfigEntry, MempoolData
from .validation import InvalidUrl, normalize_url

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: MempoolConfigEntry) -> bool:
    """Set up Mempool from a config entry."""
    try:
        client = get_client(
            hass, entry.data[CONF_BASE_URL], allow_http=entry.data.get(CONF_ALLOW_HTTP, False)
        )
    except InvalidUrl:
        raise ConfigEntryError(
            "Reconfigure the instance URL and explicitly allow HTTP if required"
        ) from None

    coordinator = MempoolDataUpdateCoordinator(hass, client, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = MempoolData(client=client, coordinator=coordinator)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: MempoolConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: MempoolConfigEntry) -> bool:
    """Preserve entry/entity IDs while moving from hostname to canonical URL IDs."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        data = dict(entry.data)
        data.setdefault(CONF_ALLOW_HTTP, False)
        data.setdefault(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        unique_id = entry.unique_id
        try:
            data[CONF_BASE_URL] = normalize_url(data[CONF_BASE_URL], allow_http=True)
            unique_id = data[CONF_BASE_URL]
        except InvalidUrl:
            # Keep the entry reconfigurable without printing the old URL.
            pass
        hass.config_entries.async_update_entry(entry, data=data, unique_id=unique_id, version=2)
    return True
