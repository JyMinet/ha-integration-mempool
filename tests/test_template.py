"""Render the documented template in Home Assistant with present/missing inputs."""

from pathlib import Path

import yaml
from homeassistant.helpers.template import Template
from homeassistant.util import dt as dt_util


async def test_mining_template_valid_unavailable_and_stale(hass):
    text = (Path(__file__).parents[1] / "mining-breakeven-template.md").read_text()
    config = yaml.safe_load(text.split("```yaml\n", 1)[1].split("```", 1)[0])["template"][0][
        "sensor"
    ][0]
    timestamp = dt_util.utcnow().isoformat()
    inputs = {
        "sensor.mempool_block_height": (900000, {}),
        "sensor.mempool_btc_price": (90000, {"aud": 140000}),
        "sensor.mempool_network_hashrate": (1000, {}),
        "sensor.mempool_avg_block_fees_144_blocks": (0.01, {}),
    }
    for entity_id, (value, attributes) in inputs.items():
        hass.states.async_set(entity_id, value, {**attributes, "last_success": timestamp})
    available = Template(config["availability"], hass)
    value = Template(config["state"], hass)
    assert available.async_render() is True
    assert float(value.async_render()) > 0
    hass.states.async_remove("sensor.mempool_avg_block_fees_144_blocks")
    assert available.async_render() is False
    hass.states.async_set(
        "sensor.mempool_avg_block_fees_144_blocks",
        0.01,
        {"last_success": "2000-01-01T00:00:00+00:00"},
    )
    assert available.async_render() is False
