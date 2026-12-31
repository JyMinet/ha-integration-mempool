"""Base entity for the Mempool integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, DOMAIN, SENSOR_GROUPS
from .coordinator import MempoolDataUpdateCoordinator


class MempoolEntity(CoordinatorEntity[MempoolDataUpdateCoordinator]):
    """Base entity for Mempool sensors."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MempoolDataUpdateCoordinator,
        description: EntityDescription,
    ) -> None:
        """Initialize the entity."""
        self._group = SENSOR_GROUPS[description.key]
        super().__init__(coordinator, context=self._group)
        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.config_entry.entry_id)},
            name="Mempool",
            manufacturer="mempool.space",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def extra_state_attributes(self) -> dict[str, str] | None:
        """Expose the successful fetch timestamp even when a group goes offline."""
        timestamp = self.coordinator.last_success.get(self._group)
        return {"last_success": timestamp.isoformat()} if timestamp else None
