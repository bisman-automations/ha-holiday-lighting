"""1.17.0: dark detection "both" (#9), and history lists a daytime run under
its own day instead of the night before (#11)."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import HomeAssistant

from .test_init import DARK, _entry, _entry_with, _holiday, _start, _state, _tick, tz  # noqa: F401


@pytest.mark.parametrize(
    ("source", "elevation", "lux", "dark"),
    [
        ("both", "-5", "3", True),
        ("both", "-5", "300", False),
        ("both", "30", "3", False),
        ("both", "-5", "unavailable", False),
        ("either", "30", "3", True),
        ("either", "-5", "300", True),
        ("either", "30", "300", False),
    ],
)
async def test_dark_detection_both(
    hass: HomeAssistant, source: str, elevation: str, lux: str, dark: bool
) -> None:
    """Both: the sun must be low and the sensor dark; either: one is enough."""
    hass.states.async_set("sensor.sun_height", elevation)
    hass.states.async_set("sensor.lux", lux)
    entry = _entry(
        dark_source=source,
        sun_source="sensor.sun_height",
        lux_sensor="sensor.lux",
        lux_threshold=20,
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.is_dark() is dark


async def test_enabling_in_daylight_with_both_keeps_lights_off(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """#9: a dark sensor reading in daylight doesn't start the lights."""
    freezer.move_to(datetime(2026, 12, 12, 14, 0, tzinfo=tz))
    calls = async_mock_service(hass, "light", "turn_on")
    async_mock_service(hass, "light", "turn_off")
    hass.states.async_set("sensor.lux", "2")
    entry = _entry(dark_source="both", lux_sensor="sensor.lux", lux_threshold=20)
    await _start(hass, entry)
    assert not calls
    assert _state(hass, "status") == "waiting_for_dark"


async def test_both_is_offered_and_needs_a_sensor(hass: HomeAssistant) -> None:
    from custom_components.holiday_lighting.config_flow import _validate_schedule  # noqa: PLC0415
    from custom_components.holiday_lighting.const import DARK_SOURCES  # noqa: PLC0415

    assert "both" in DARK_SOURCES
    assert _validate_schedule({"dark_source": "both"}) == {
        "lux_sensor": "lux_sensor_required"
    }
    assert _validate_schedule({"dark_source": "both", "lux_sensor": "sensor.lux"}) == {}


async def test_morning_run_is_listed_under_its_own_day(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """#11: lights turned on and off in the morning belong to that day."""
    freezer.move_to(datetime(2026, 12, 11, 18, 0, tzinfo=tz))
    async_mock_service(hass, "light", "turn_on")
    async_mock_service(hass, "light", "turn_off")
    entry = _entry_with(
        _holiday("Christmas", kind="yearly", start="12-01", end="12-26"),
    )
    with patch(DARK, return_value=True):
        await _start(hass, entry)
    controller = entry.runtime_data
    # Last night ran as usual and is listed under its evening.
    with patch(DARK, return_value=False):
        await _tick(hass, freezer, datetime(2026, 12, 11, 23, 1, tzinfo=tz))
    assert [h["night"] for h in controller.history] == ["2026-12-11"]

    # A test the next morning: on at 09:40, off by hand two minutes later.
    freezer.move_to(datetime(2026, 12, 12, 9, 40, tzinfo=tz))
    await controller.async_force_on()
    await hass.async_block_till_done(wait_background_tasks=True)
    freezer.move_to(datetime(2026, 12, 12, 9, 42, tzinfo=tz))
    await controller.async_force_off()
    await hass.async_block_till_done(wait_background_tasks=True)

    nights = [h["night"] for h in controller.history]
    # The morning run is its own day, and last night's entry is kept.
    assert nights == ["2026-12-11", "2026-12-12"]


async def test_after_midnight_start_counts_for_the_evening(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """Lights that came on after midnight, in the dark, stay with the night."""
    freezer.move_to(datetime(2026, 12, 12, 0, 30, tzinfo=tz))
    async_mock_service(hass, "light", "turn_on")
    async_mock_service(hass, "light", "turn_off")
    entry = _entry_with(
        _holiday("Christmas", kind="yearly", start="12-01", end="12-26"),
        off_time="02:00:00",
    )
    with patch(DARK, return_value=True):
        await _start(hass, entry)
        await _tick(hass, freezer, datetime(2026, 12, 12, 2, 1, tzinfo=tz))
    assert [h["night"] for h in entry.runtime_data.history] == ["2026-12-11"]
