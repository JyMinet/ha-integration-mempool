"""Typed runtime data for the Mempool integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry

from .api import MempoolApiClient
from .coordinator import MempoolDataUpdateCoordinator


@dataclass
class MempoolData:
    """Runtime data stored in the config entry."""

    client: MempoolApiClient
    coordinator: MempoolDataUpdateCoordinator


type MempoolConfigEntry = ConfigEntry[MempoolData]
