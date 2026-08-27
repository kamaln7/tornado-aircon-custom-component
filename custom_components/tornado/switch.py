"""Platform for the Tornado AC health (anion/ionizer) switch."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .climate import AuxCloudDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tornado health switches."""
    entry_data = hass.data[DOMAIN][config_entry.entry_id]
    coordinator = entry_data["coordinator"]

    # Only devices that actually report ac_health have the feature; a switch that
    # can't read or write anything is worse than no switch.
    async_add_entities(
        TornadoHealthSwitch(coordinator, device_id)
        for device_id, device in coordinator.data.items()
        if "ac_health" in device.get("params", {})
    )


class TornadoHealthSwitch(SwitchEntity):
    """Representation of a Tornado AC's health (anion/ionizer) mode."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_name = "Health"
    _attr_icon = "mdi:air-purifier"

    def __init__(
        self, coordinator: AuxCloudDataUpdateCoordinator, device_id: str
    ) -> None:
        """Initialize the switch."""
        self._coordinator = coordinator
        self._device_id = device_id
        self._attr_unique_id = f"{device_id}_health"
        friendly_name = coordinator.data[device_id].get("friendlyName")
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device_id)},
            "name": f"Tornado AC {friendly_name}",
            "manufacturer": "Tornado",
            "model": "AUX Cloud",
        }
        coordinator.async_add_listener(self._handle_coordinator_update)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self._coordinator.last_update_success and self._device is not None

    @property
    def _device(self) -> dict | None:
        """Get current device data from coordinator."""
        if not self._coordinator.data:
            return None
        return self._coordinator.data.get(self._device_id)

    @property
    def is_on(self) -> bool | None:
        """Return true if health mode is on."""
        if not self._device:
            return None
        return bool(self._device.get("params", {}).get("ac_health", 0))

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from coordinator."""
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()
        self._handle_coordinator_update()

    async def _set_health(self, value: int) -> None:
        """Set the ac_health device parameter."""
        try:
            updated_params = await self._coordinator.api.set_device_params(
                self._device, {"ac_health": value}
            )
        except Exception:
            _LOGGER.exception("Error setting health mode for %s", self._device_id)
            return

        self._device.setdefault("params", {}).update(updated_params)
        self.async_write_ha_state()

    async def async_turn_on(self) -> None:
        """Turn health mode on."""
        await self._set_health(1)

    async def async_turn_off(self) -> None:
        """Turn health mode off."""
        await self._set_health(0)
