"""Typed color codes (#FFB46B, 255, 180, 107) in the color lists."""

from __future__ import annotations

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.holiday_lighting.schedule import parse_color_code
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from .flow_schema import serialize_schema
from .test_init import _entry


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("#ffb46b", "#FFB46B"),
        ("FFB46B", "#FFB46B"),
        (" 255, 180, 107 ", "#FFB46B"),
        ("255 180 107", "#FFB46B"),
        ("rgb(255,180,107)", "#FFB46B"),
        ("orange", "#FFA500"),
    ],
)
def test_parse_color_code(code: str, expected: str) -> None:
    assert parse_color_code(code) == expected


@pytest.mark.parametrize("code", ["#FFB46", "256, 0, 0", "warmish", "1, 2"])
def test_parse_color_code_refuses(code: str) -> None:
    with pytest.raises(ValueError):
        parse_color_code(code)


async def _setup(hass: HomeAssistant) -> MockConfigEntry:
    entry = _entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    return entry


async def test_holiday_colors_from_typed_codes(hass: HomeAssistant) -> None:
    """A typed code wins over the picker; a bad one is refused."""
    entry = await _setup(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "holiday"), context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"preset": "independence_day"}
    )
    fields = {f["name"]: f for f in serialize_schema(result["data_schema"])}
    item_fields = fields["colors"]["selector"]["object"]["fields"]
    assert "text" in item_fields["code"]["selector"]
    assert item_fields["color"]["required"] is False

    form = {
        "name": "Warm white",
        "start": "12-01",
        "end": "12-31",
        "lights": ["light.garage", "light.porch"],
        "mode": "rotate",
        "interval": 30,
        "transition": 2,
        "colors": [{"name": "Warm", "code": "300, 0, 0"}],
    }
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], form
    )
    assert result["errors"] == {"colors": "invalid_color_code"}

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        form
        | {
            "colors": [
                {"name": "Warm", "color": [255, 255, 255], "code": "255, 180, 107"},
                {"code": "#00ff00"},
                {"color": [0, 0, 255]},
            ]
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    sub = next(s for s in entry.subentries.values() if s.title == "Warm white")
    assert sub.data["colors"] == ["#FFB46B", "#00FF00", "#0000FF"]
    assert sub.data["color_names"] == ["Warm", "#00FF00", "#0000FF"]


async def test_default_colors_from_typed_codes(hass: HomeAssistant) -> None:
    entry = await _setup(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], dict(entry.options) | {"default_colors": [{"code": "nope"}]}
    )
    assert result["errors"] == {"default_colors": "invalid_color_code"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        dict(entry.options) | {"default_colors": [{"name": "Warm", "code": "#FFB46B"}]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["default_colors"] == ["#FFB46B"]
    assert entry.options["default_color_names"] == ["Warm"]
