"""Constants for the Mempool integration."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "mempool"
ATTRIBUTION = "Data provided by mempool.space"

DEFAULT_BASE_URL = "https://mempool.space"
CONF_BASE_URL = "base_url"
DEFAULT_UPDATE_INTERVAL = 300  # seconds
CONF_ALLOW_HTTP = "allow_http"
CONF_UPDATE_INTERVAL = "update_interval"
REQUEST_TIMEOUT = 10
UPDATE_TIMEOUT = 25
MAX_RESPONSE_BYTES = 524288
MAX_RETRY_AFTER = 86400
GROUPS = (
    "fees",
    "mempool",
    "latest_block",
    "difficulty_adjustment",
    "hashrate",
    "reward_stats",
    "price",
)
SENSOR_GROUPS = {
    **dict.fromkeys(
        ("fastest_fee", "half_hour_fee", "hour_fee", "economy_fee", "minimum_fee"), "fees"
    ),
    **dict.fromkeys(("mempool_tx_count", "mempool_size"), "mempool"),
    **dict.fromkeys(("block_height", "latest_block_miner"), "latest_block"),
    **dict.fromkeys(
        ("difficulty_progress", "difficulty_change", "remaining_blocks"), "difficulty_adjustment"
    ),
    **dict.fromkeys(("network_hashrate", "network_difficulty"), "hashrate"),
    **dict.fromkeys(("total_miners_reward", "avg_block_fees", "avg_tx_fee"), "reward_stats"),
    "btc_price": "price",
}
