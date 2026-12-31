"""Exercise real Home Assistant flows, migration, entities, outages and unload."""

import json
from datetime import timedelta
from unittest.mock import patch

import pytest
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER, ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.mempool import async_migrate_entry
from custom_components.mempool.api import MempoolApiConnectionError, MempoolApiResponseError
from custom_components.mempool.diagnostics import async_get_config_entry_diagnostics
from custom_components.mempool.validation import InvalidData


def make_entry(hass, *, version=2, base_url="https://mempool.example", unique_id=None):
    entry = MockConfigEntry(
        domain="mempool",
        title="Mempool",
        version=version,
        unique_id=unique_id or base_url,
        data={"base_url": base_url, "allow_http": False, "update_interval": 300},
    )
    entry.add_to_hass(hass)
    return entry


def state(hass, entry, key):
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", "mempool", f"{entry.entry_id}_{key}")
    assert entity_id is not None
    return hass.states.get(entity_id)


async def test_setup_creates_18_sensors_and_unloads(hass, mock_api):
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    assert len(er.async_entries_for_config_entry(registry, entry.entry_id)) == 18
    assert state(hass, entry, "fastest_fee").state == "0.3"
    assert state(hass, entry, "block_height").state == "900000"
    assert state(hass, entry, "btc_price").attributes["eur"] == 85000
    assert "last_success" in state(hass, entry, "btc_price").attributes
    coordinator = entry.runtime_data.coordinator
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert not coordinator._listeners


async def test_price_outage_isolated_and_recovers(hass, mock_api):
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    mock_api["price"].side_effect = MempoolApiConnectionError("offline")
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "btc_price").state == "unavailable"
    assert "eur" not in state(hass, entry, "btc_price").attributes
    assert state(hass, entry, "fastest_fee").state == "0.3"
    assert state(hass, entry, "block_height").state == "900000"
    mock_api["price"].side_effect = None
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "btc_price").state == "90000"


async def test_partial_backend_can_load_on_first_refresh(hass, mock_api):
    mock_api["price"].side_effect = InvalidData("invalid data")
    mock_api["hashrate"].side_effect = MempoolApiResponseError(404)
    mock_api["reward_stats"].side_effect = MempoolApiResponseError(404)
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert state(hass, entry, "fastest_fee").state == "0.3"
    assert state(hass, entry, "network_hashrate").state == "unavailable"


async def test_total_outage_retries_setup(hass, mock_api):
    for key, mock in mock_api.items():
        if key != "backend":
            mock.side_effect = MempoolApiConnectionError("offline")
    entry = make_entry(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_migration_preserves_entry_and_registered_entity_ids(hass, mock_api):
    entry = make_entry(hass, version=1, unique_id="mempool.example")
    registry = er.async_get(hass)
    previous = registry.async_get_or_create(
        "sensor",
        "mempool",
        f"{entry.entry_id}_fastest_fee",
        suggested_object_id="existing_bitcoin_fee",
        config_entry=entry,
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.version == 2
    assert entry.unique_id == "https://mempool.example"
    assert state(hass, entry, "fastest_fee").entity_id == previous.entity_id


async def test_stale_data_is_unavailable(hass, mock_api):
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data.coordinator
    coordinator.last_success["fees"] = dt_util.utcnow() - timedelta(seconds=coordinator.max_age + 1)
    coordinator.async_update_listeners()
    assert state(hass, entry, "fastest_fee").state == "unavailable"


async def test_only_enabled_groups_are_polled(hass, mock_api):
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data.coordinator
    with patch.object(coordinator, "async_contexts", return_value=iter(["fees"])):
        for mock in mock_api.values():
            mock.reset_mock()
        await coordinator.async_refresh()
    mock_api["fees"].assert_awaited_once()
    mock_api["price"].assert_not_awaited()


@pytest.mark.parametrize(
    "url,error",
    [
        ("http://[", "invalid_url"),
        ("https://name:dummy-secret@example.com", "invalid_url"),
        ("http://example.com", "http_not_allowed"),
    ],
)
async def test_flow_invalid_inputs_are_form_errors(hass, mock_api, url, error, caplog):
    result = await hass.config_entries.flow.async_init(
        "mempool", context={"source": SOURCE_USER}, data={"base_url": url}
    )
    assert result["type"] == "form"
    assert result["errors"] == {"base": error}
    mock_api["backend"].assert_not_awaited()
    assert "dummy-secret" not in caplog.text


async def test_flow_accepts_two_ports_but_rejects_duplicate(hass, mock_api):
    make_entry(hass, base_url="https://example.com:8000")
    with patch("custom_components.mempool.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_init(
            "mempool",
            context={"source": SOURCE_USER},
            data={"base_url": "https://example.com:9000"},
        )
    assert result["type"] == "create_entry"
    result = await hass.config_entries.flow.async_init(
        "mempool", context={"source": SOURCE_USER}, data={"base_url": "https://example.com:8000/"}
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"


async def test_flow_rejects_invalid_backend(hass, mock_api):
    mock_api["backend"].side_effect = InvalidData("invalid backend")
    result = await hass.config_entries.flow.async_init(
        "mempool", context={"source": SOURCE_USER}, data={"base_url": "https://example.com"}
    )
    assert result["errors"] == {"base": "invalid_response"}


async def test_reconfigure_changes_url_without_replacing_entry(hass, mock_api):
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    previous = state(hass, entry, "fastest_fee").entity_id
    result = await hass.config_entries.flow.async_init(
        "mempool",
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        data={"base_url": "https://new.example:8443/bitcoin", "update_interval": 600},
    )
    assert result["type"] == "abort"
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.data["base_url"] == "https://new.example:8443/bitcoin"
    assert entry.runtime_data.coordinator.update_interval.total_seconds() == 600
    assert state(hass, entry, "fastest_fee").entity_id == previous


async def test_diagnostics_contain_no_connection_identity(hass, mock_api):
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await async_get_config_entry_diagnostics(hass, entry)
    serialized = json.dumps(result)
    assert "mempool.example" not in serialized
    assert "https://" not in serialized
    assert result["available"]["fees"] is True


async def test_existing_http_requires_explicit_reconfiguration(hass, mock_api):
    entry = make_entry(hass, version=1, base_url="http://localhost:4080", unique_id="localhost")
    assert await async_migrate_entry(hass, entry)
    assert entry.data["allow_http"] is False
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_ERROR
    result = await hass.config_entries.flow.async_init(
        "mempool",
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
        data={"base_url": "http://localhost:4080", "allow_http": True},
    )
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_french_sensor_names(hass, mock_api):
    hass.config.language = "fr"
    entry = make_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert "Frais les plus rapides" in state(hass, entry, "fastest_fee").attributes["friendly_name"]
