"""Use real Home Assistant fixtures with local HTTP and mocked remote APIs."""

import copy
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.mempool.api import MempoolApiClient

pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True, scope="session")
def initialize_dns_library():
    """Initialize c-ares' process-wide shutdown worker before leak checks."""
    import pycares

    channel = pycares.Channel()
    channel.close()
    yield


@pytest.fixture(autouse=True, scope="session")
def mock_bluetooth_adapters():
    """Avoid unrelated Bluetooth hardware setup in these network-only tests."""
    yield


FEES = {
    "fastestFee": 0.3,
    "halfHourFee": 0.2,
    "hourFee": 0.15,
    "economyFee": 0.1,
    "minimumFee": 0.1,
}
DATA = {
    "fees": FEES,
    "mempool": {"count": 100, "vsize": 50000},
    "latest_block": {
        "height": 900000,
        "extras": {"pool": {"name": "Audit Pool", "slug": "audit-pool", "minerNames": []}},
    },
    "difficulty_adjustment": {
        "progressPercent": 60,
        "difficultyChange": -2,
        "remainingBlocks": 800,
    },
    "hashrate": {"currentHashrate": 1e21, "currentDifficulty": 1e14},
    "reward_stats": {"totalReward": 45000000000, "totalFee": 144000000, "totalTx": 10000},
    "price": {"USD": 90000, "EUR": 85000, "AUD": 140000},
}
METHODS = {
    "fees": "async_get_fees",
    "mempool": "async_get_mempool",
    "latest_block": "async_get_latest_block",
    "difficulty_adjustment": "async_get_difficulty_adjustment",
    "hashrate": "async_get_hashrate",
    "reward_stats": "async_get_reward_stats",
    "price": "async_get_prices",
}


@pytest.fixture(autouse=True)
def custom_integrations(enable_custom_integrations):
    """Allow the integration loader to see the local custom component."""


@pytest.fixture
def mock_api():
    """Mock endpoint methods while keeping real coordinator, entities and flows."""
    mocks = {}
    patches = []
    for group, method in METHODS.items():
        patcher = patch.object(
            MempoolApiClient, method, AsyncMock(return_value=copy.deepcopy(DATA[group]))
        )
        mocks[group] = patcher.start()
        patches.append(patcher)
    patcher = patch.object(
        MempoolApiClient, "async_get_backend_info", AsyncMock(return_value={"version": "3.2.1"})
    )
    mocks["backend"] = patcher.start()
    patches.append(patcher)
    yield mocks
    for patcher in reversed(patches):
        patcher.stop()
