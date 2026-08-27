"""Tests for the Tornado AC health switch."""

from copy import deepcopy
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.tornado.climate import AuxCloudDataUpdateCoordinator
from custom_components.tornado.const import DOMAIN
from custom_components.tornado.switch import TornadoHealthSwitch, async_setup_entry

MOCK_DEVICE_WITH_HEALTH = {
    "endpointId": "health_device_id",
    "friendlyName": "Lounge AC",
    "params": {"pwr": 1, "ac_health": 0},
}

MOCK_DEVICE_NO_HEALTH = {
    "endpointId": "no_health_device_id",
    "friendlyName": "Bedroom AC",
    "params": {"pwr": 1},
}


def assert_set_device_params(mock_api: MagicMock, params: dict[str, int]) -> None:
    """Assert the most recent command sent to the test device."""
    mock_api.set_device_params.assert_awaited()
    _device, actual_params = mock_api.set_device_params.await_args.args
    assert actual_params == params


@pytest.fixture
def mock_api() -> MagicMock:
    """Create a mock AuxCloud API with one health-capable and one plain device."""
    api = MagicMock()
    api.get_devices = AsyncMock(
        return_value=[
            deepcopy(MOCK_DEVICE_WITH_HEALTH),
            deepcopy(MOCK_DEVICE_NO_HEALTH),
        ]
    )
    api.set_device_params = AsyncMock(side_effect=lambda _device, params: params)
    return api


@pytest.fixture
async def coordinator(
    hass: HomeAssistant, mock_api: MagicMock
) -> AuxCloudDataUpdateCoordinator:
    """Create a mocked coordinator with both devices loaded."""
    coordinator = AuxCloudDataUpdateCoordinator(hass, mock_api)
    await coordinator.async_refresh()
    return coordinator


@pytest.fixture
async def switch(
    hass: HomeAssistant, coordinator: AuxCloudDataUpdateCoordinator
) -> TornadoHealthSwitch:
    """Create a mocked health switch for the health-capable device."""
    entity = TornadoHealthSwitch(coordinator, MOCK_DEVICE_WITH_HEALTH["endpointId"])
    entity.entity_id = "switch.test_ac_health"
    entity.hass = hass
    await entity.async_added_to_hass()
    return entity


async def test_setup_entry_only_creates_switch_for_health_capable_device(
    hass: HomeAssistant, coordinator: AuxCloudDataUpdateCoordinator, mock_api: MagicMock
) -> None:
    """Devices that don't report ac_health must not get a switch entity."""
    hass.data[DOMAIN] = {"entry_id": {"client": mock_api, "coordinator": coordinator}}
    added: list[TornadoHealthSwitch] = []

    config_entry = MagicMock()
    config_entry.entry_id = "entry_id"

    await async_setup_entry(hass, config_entry, added.extend)

    assert len(added) == 1
    assert added[0].unique_id == f"{MOCK_DEVICE_WITH_HEALTH['endpointId']}_health"


async def test_is_on_reflects_device_param(switch: TornadoHealthSwitch) -> None:
    """The switch state must mirror the device's ac_health param."""
    assert switch.is_on is False


async def test_turn_on(switch: TornadoHealthSwitch, mock_api: MagicMock) -> None:
    """Turning on sends ac_health=1 and updates local state."""
    await switch.async_turn_on()
    assert_set_device_params(mock_api, {"ac_health": 1})
    assert switch.is_on is True


async def test_turn_off(switch: TornadoHealthSwitch, mock_api: MagicMock) -> None:
    """Turning off sends ac_health=0 and updates local state."""
    await switch.async_turn_on()
    await switch.async_turn_off()
    assert_set_device_params(mock_api, {"ac_health": 0})
    assert switch.is_on is False
