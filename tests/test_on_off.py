"""Plain on/off devices: switches and lights turned on with the colors.

Each holiday can have its own (a Christmas tree outlet), the settings can
add some for every holiday night and some for default nights. They're never
given a color, they follow the same schedule as the colored lights, a hand
change leaves them alone for the night, and their previous state comes back.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_mock_service

from homeassistant.core import Context, HomeAssistant

from .flow_schema import serialize_schema
from .test_init import DARK, LIGHTS, _entry, _entry_with, _holiday, _start, _tick, tz  # noqa: F401

TREE = "switch.tree_outlet"
PORCH = "switch.porch_outlet"
MANTEL = "light.mantel"


def _ids(calls) -> set[str]:
    """Every entity a list of service calls named."""
    found: set[str] = set()
    for call in calls:
        ids = call.data["entity_id"]
        found.update([ids] if isinstance(ids, str) else ids)
    return found


async def _begin(
    hass: HomeAssistant, entry, freezer: FrozenDateTimeFactory, when: datetime
) -> dict:
    """Set up while it's light, then get dark at `when`.

    The switch services are mocked after setup: setting up Holiday
    Lighting's own Enabled switch registers the real ones.
    """
    for entity_id in (*LIGHTS, TREE, PORCH, MANTEL):
        if hass.states.get(entity_id) is None:
            hass.states.async_set(entity_id, "off")
    calls = {
        "light_on": async_mock_service(hass, "light", "turn_on"),
        "light_off": async_mock_service(hass, "light", "turn_off"),
    }
    with patch(DARK, return_value=False):
        await _start(hass, entry)
    calls["switch_on"] = async_mock_service(hass, "switch", "turn_on")
    calls["switch_off"] = async_mock_service(hass, "switch", "turn_off")
    with patch(DARK, return_value=True):
        await _tick(hass, freezer, when)
    return calls


def _christmas(**data):
    return _holiday("Christmas", kind="yearly", start="12-01", end="12-26", **data)


async def test_on_off_devices_follow_the_holiday(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """The holiday's own and the every-holiday devices come on at dark and go
    off at the off time, without colors."""
    freezer.move_to(datetime(2026, 12, 5, 16, 0, tzinfo=tz))
    entry = _entry_with(_christmas(on_off=[TREE]), holiday_on_off=[PORCH])
    calls = await _begin(hass, entry, freezer, datetime(2026, 12, 5, 17, 0, tzinfo=tz))
    assert _ids(calls["switch_on"]) == {TREE, PORCH}
    # The colors go to the lights only, never to a switch.
    assert _ids(calls["light_on"]) == set(LIGHTS)

    # Color steps don't touch the switches again.
    calls["switch_on"].clear()
    await _tick(hass, freezer, datetime(2026, 12, 5, 17, 1, tzinfo=tz))
    assert not calls["switch_on"]

    await _tick(hass, freezer, datetime(2026, 12, 5, 23, 1, tzinfo=tz))
    assert _ids(calls["switch_off"]) == {TREE, PORCH}
    assert _ids(calls["light_off"]) == set(LIGHTS)


async def test_each_holiday_has_its_own_devices(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """The tree outlet belongs to Christmas; Halloween only gets the
    every-holiday devices."""
    freezer.move_to(datetime(2026, 10, 31, 16, 0, tzinfo=tz))
    entry = _entry_with(
        _christmas(on_off=[TREE]),
        _holiday("Halloween", kind="yearly", start="10-24", end="10-31"),
        holiday_on_off=[PORCH],
    )
    calls = await _begin(hass, entry, freezer, datetime(2026, 10, 31, 17, 0, tzinfo=tz))
    assert _ids(calls["switch_on"]) == {PORCH}
    controller = entry.runtime_data
    assert controller.running.name == "Halloween"
    assert controller.running.on_off == [PORCH]
    christmas = next(h for h in controller.holidays.values() if h.name == "Christmas")
    assert christmas.on_off == [PORCH, TREE]


async def test_a_light_in_the_colors_gets_its_color(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """A light picked for the colors and as on/off is shown in color only;
    a light only in the on/off list is turned on as it is."""
    freezer.move_to(datetime(2026, 12, 5, 16, 0, tzinfo=tz))
    entry = _entry_with(_christmas(on_off=["light.tree", MANTEL]))
    calls = await _begin(hass, entry, freezer, datetime(2026, 12, 5, 17, 0, tzinfo=tz))
    controller = entry.runtime_data
    assert controller.running.on_off == [MANTEL]
    assert controller.all_on_off == [MANTEL]
    plain = [c.data for c in calls["light_on"] if MANTEL in c.data["entity_id"]]
    assert plain == [{"entity_id": [MANTEL]}]
    colored = [c for c in calls["light_on"] if "light.tree" in c.data["entity_id"]]
    assert colored
    assert all("rgb_color" in c.data for c in colored)


async def test_default_nights_without_default_colors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """On/off devices for default nights work with no default colors: only
    they come on, and the default lights stay off."""
    freezer.move_to(datetime(2026, 11, 10, 16, 0, tzinfo=tz))
    entry = _entry_with(_christmas(), default_on_off=[PORCH])
    calls = await _begin(hass, entry, freezer, datetime(2026, 11, 10, 17, 0, tzinfo=tz))
    assert _ids(calls["switch_on"]) == {PORCH}
    assert not calls["light_on"]
    assert hass.states.get("sensor.holiday_lighting_status").state == "on"

    await _tick(hass, freezer, datetime(2026, 11, 10, 23, 1, tzinfo=tz))
    assert _ids(calls["switch_off"]) == {PORCH}
    assert not calls["light_off"]


async def test_default_nights_with_default_colors(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """With default colors too, the default lights get the colors and the
    default nights' devices come on with them; holiday devices don't."""
    freezer.move_to(datetime(2026, 11, 10, 16, 0, tzinfo=tz))
    entry = _entry_with(
        _christmas(on_off=[TREE]),
        default_colors=["#FFFFFF"],
        default_on_off=[PORCH],
        holiday_on_off=[MANTEL],
    )
    calls = await _begin(hass, entry, freezer, datetime(2026, 11, 10, 17, 0, tzinfo=tz))
    assert _ids(calls["switch_on"]) == {PORCH}
    assert _ids(calls["light_on"]) == set(LIGHTS)


async def test_a_switch_changed_by_hand_is_left_alone(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """Someone switching the tree off keeps it theirs for the night."""
    freezer.move_to(datetime(2026, 12, 5, 16, 0, tzinfo=tz))
    entry = _entry_with(_christmas(on_off=[TREE, PORCH]))
    calls = await _begin(hass, entry, freezer, datetime(2026, 12, 5, 17, 0, tzinfo=tz))
    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": TREE},
        blocking=True,
        context=Context(user_id="abc"),
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    controller = entry.runtime_data
    assert TREE in controller.night.overridden
    assert controller.on_off_state(TREE) == "manual"

    calls["switch_off"].clear()
    await _tick(hass, freezer, datetime(2026, 12, 5, 23, 1, tzinfo=tz))
    assert _ids(calls["switch_off"]) == {PORCH}


async def test_disabling_puts_switches_back(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """Turning holiday lighting off restores each device: one that was on
    stays on, one that was off goes back off."""
    freezer.move_to(datetime(2026, 12, 5, 16, 0, tzinfo=tz))
    hass.states.async_set(PORCH, "on")
    entry = _entry_with(_christmas(on_off=[TREE, PORCH]))
    calls = await _begin(hass, entry, freezer, datetime(2026, 12, 5, 17, 0, tzinfo=tz))
    assert _ids(calls["switch_on"]) == {TREE, PORCH}
    calls["switch_on"].clear()
    await entry.runtime_data.async_set_enabled(False)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert [c.data for c in calls["switch_off"]] == [{"entity_id": TREE}]
    assert [c.data for c in calls["switch_on"]] == [{"entity_id": PORCH}]


async def test_dashboard_lists_and_leaves_out_devices(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    tz,  # noqa: F811
) -> None:
    """The page shows the on/off devices, and one can be left out tonight
    and put back."""
    from custom_components.holiday_lighting.dashboard import dashboard_state

    freezer.move_to(datetime(2026, 12, 5, 16, 0, tzinfo=tz))
    entry = _entry_with(_christmas(on_off=[TREE]))
    calls = await _begin(hass, entry, freezer, datetime(2026, 12, 5, 17, 0, tzinfo=tz))
    controller = entry.runtime_data
    hass.states.async_set(TREE, "on")
    state = dashboard_state(controller, False)
    assert [row["entity_id"] for row in state["on_off"]] == [TREE]
    assert state["on_off"][0]["state"] == "on"
    assert state["shown"]["on_off"] == 1
    assert TREE not in [row["entity_id"] for row in state["lights"]]

    calls["switch_off"].clear()
    await controller.async_set_light(TREE, "leave_out")
    assert _ids(calls["switch_off"]) == {TREE}
    assert controller.on_off_state(TREE) == "left_out"

    calls["switch_on"].clear()
    await controller.async_set_light(TREE, "include")
    assert _ids(calls["switch_on"]) == {TREE}

    # Left out, the end of the night doesn't touch it.
    await controller.async_set_light(TREE, "leave_out")
    calls["switch_off"].clear()
    await _tick(hass, freezer, datetime(2026, 12, 5, 23, 1, tzinfo=tz))
    assert TREE not in _ids(calls["switch_off"])


async def test_forms_offer_switches_and_lights(hass: HomeAssistant) -> None:
    """The holiday form and the settings have the on/off pickers."""
    entry = _entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    fields = {f["name"]: f for f in serialize_schema(result["data_schema"])}
    for key in ("default_on_off", "holiday_on_off"):
        assert fields[key]["selector"]["entity"]["domain"] == ["light", "switch"]
        assert fields[key]["selector"]["entity"]["multiple"] is True
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        dict(entry.options) | {"default_on_off": [PORCH], "holiday_on_off": [TREE]},
    )
    assert entry.options["default_on_off"] == [PORCH]
    assert entry.options["holiday_on_off"] == [TREE]

    sub_id = next(iter(entry.subentries))
    result = await entry.start_subentry_reconfigure_flow(hass, sub_id)
    fields = {f["name"]: f for f in serialize_schema(result["data_schema"])}
    assert fields["on_off"]["selector"]["entity"]["domain"] == ["light", "switch"]
