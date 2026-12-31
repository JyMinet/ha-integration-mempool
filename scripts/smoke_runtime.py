"""Load an installation ZIP in an isolated real Home Assistant runtime.

Run with the target HA installed: python scripts/smoke_runtime.py path/to/install.zip
Remote API methods are mocked; Home Assistant, its registries and flows are real.
No existing Home Assistant configuration is read or changed.
"""

import argparse
import asyncio
import copy
import sys
import zipfile
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch

from homeassistant import bootstrap, loader
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er


async def check(archive_path: Path) -> None:
    """Exercise the installed archive without relying on version-specific fixtures."""
    with TemporaryDirectory(prefix="mempool-runtime-") as temporary:
        config_dir = Path(temporary)
        with zipfile.ZipFile(archive_path) as archive:
            for name in archive.namelist():
                path = Path(name)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError("Invalid archive path")
            archive.extractall(config_dir)
        sys.path.insert(0, temporary)
        from custom_components.mempool.api import MempoolApiClient, MempoolApiConnectionError
        from custom_components.mempool.diagnostics import async_get_config_entry_diagnostics

        data = {
            "async_get_backend_info": {"version": "3.2.1"},
            "async_get_fees": {
                "fastestFee": 0.3,
                "halfHourFee": 0.2,
                "hourFee": 0.15,
                "economyFee": 0.1,
                "minimumFee": 0.1,
            },
            "async_get_mempool": {"count": 100, "vsize": 50000},
            "async_get_latest_block": {"height": 900000, "extras": {"pool": {"name": "Test pool"}}},
            "async_get_difficulty_adjustment": {
                "progressPercent": 60,
                "difficultyChange": -2,
                "remainingBlocks": 800,
            },
            "async_get_hashrate": {"currentHashrate": 1e21, "currentDifficulty": 1e14},
            "async_get_reward_stats": {
                "totalReward": 45000000000,
                "totalFee": 144000000,
                "totalTx": 10000,
            },
            "async_get_prices": {"USD": 90000, "EUR": 85000},
        }
        patches = []
        mocks = {}
        for method, payload in data.items():
            patcher = patch.object(
                MempoolApiClient, method, AsyncMock(return_value=copy.deepcopy(payload))
            )
            mocks[method] = patcher.start()
            patches.append(patcher)
        hass = HomeAssistant(temporary)
        hass.config.skip_pip = True
        loader.async_setup(hass)
        try:
            result = await bootstrap.async_from_config_dict(
                {
                    "homeassistant": {
                        "name": "Mempool test",
                        "time_zone": "UTC",
                        "latitude": 0,
                        "longitude": 0,
                        "elevation": 0,
                        "unit_system": "metric",
                    }
                },
                hass,
            )
            assert result is hass
            print("PASS: isolated Home Assistant bootstrap", version("homeassistant"))
            result = await hass.config_entries.flow.async_init(
                "mempool",
                context={"source": SOURCE_USER},
                data={"base_url": "https://mempool.example"},
            )
            assert result["type"] == "create_entry", result
            entry = result["result"]
            await hass.async_block_till_done()
            assert entry.state is ConfigEntryState.LOADED, entry.state
            registry = er.async_get(hass)
            assert len(er.async_entries_for_config_entry(registry, entry.entry_id)) == 18
            print("PASS: configuration and 18 real registered sensors")

            def state(key):
                entity_id = registry.async_get_entity_id(
                    "sensor", "mempool", f"{entry.entry_id}_{key}"
                )
                return hass.states.get(entity_id)

            original_id = state("fastest_fee").entity_id
            assert state("fastest_fee").state == "0.3"
            mocks["async_get_prices"].side_effect = MempoolApiConnectionError("offline")
            await entry.runtime_data.coordinator.async_refresh()
            assert state("btc_price").state == "unavailable"
            assert state("fastest_fee").state == "0.3"
            print("PASS: isolated price failure")
            mocks["async_get_prices"].side_effect = None
            await entry.runtime_data.coordinator.async_refresh()
            assert state("btc_price").state == "90000"
            print("PASS: automatic group recovery")
            result = await hass.config_entries.flow.async_init(
                "mempool",
                context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
                data={"base_url": "https://other.example:8443/bitcoin", "update_interval": 600},
            )
            assert result["reason"] == "reconfigure_successful", result
            await hass.async_block_till_done()
            assert state("fastest_fee").entity_id == original_id
            assert entry.runtime_data.coordinator.update_interval.total_seconds() == 600
            print("PASS: reconfigure and stable entity IDs")
            diagnostics = await async_get_config_entry_diagnostics(hass, entry)
            assert "other.example" not in str(diagnostics)
            assert diagnostics["available"]["fees"]
            print("PASS: redacted diagnostics")
            coordinator = entry.runtime_data.coordinator
            assert await hass.config_entries.async_unload(entry.entry_id)
            assert not coordinator._listeners
            print("PASS: clean unload")
        finally:
            await hass.async_stop(force=True)
            for patcher in reversed(patches):
                patcher.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    asyncio.run(check(parser.parse_args().archive))
