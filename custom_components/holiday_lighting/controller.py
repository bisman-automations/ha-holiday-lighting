"""The Holiday Lighting controller: decides when lights run and drives them."""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
import json
import logging
import random
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_BRIGHTNESS_PCT,
    ATTR_COLOR_MODE,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_HS_COLOR,
    ATTR_RGB_COLOR,
    ATTR_RGBW_COLOR,
    ATTR_RGBWW_COLOR,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    ATTR_XY_COLOR,
    DOMAIN as LIGHT_DOMAIN,
    ColorMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_DOMAIN,
    ATTR_ENTITY_ID,
    ATTR_SERVICE,
    ATTR_SERVICE_DATA,
    EVENT_CALL_SERVICE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    HomeAssistant,
    State,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import issue_registry as ir, target as target_helpers
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ALL_NIGHT,
    CONF_BRIGHTNESS,
    CONF_CALENDAR,
    CONF_COLOR_NAMES,
    CONF_COLORS,
    CONF_DARK_SOURCE,
    CONF_DEFAULT_COLOR_NAMES,
    CONF_DEFAULT_COLORS,
    CONF_DEFAULT_LIGHTS,
    CONF_DEFAULT_ON_OFF,
    CONF_HOLIDAY_ON_OFF,
    CONF_INTERVAL,
    CONF_KEYWORD,
    CONF_KIND,
    CONF_LIGHTS,
    CONF_LUX_SENSOR,
    CONF_LUX_THRESHOLD,
    CONF_MODE,
    CONF_MUSIC,
    CONF_MUSIC_ENABLED,
    CONF_MUSIC_PLAYERS,
    CONF_MUSIC_VOLUME,
    CONF_NAME,
    CONF_OFF_TIME,
    CONF_ON_DURATION,
    CONF_ON_OFF,
    CONF_RESPECT_MANUAL,
    CONF_SUN_ELEVATION,
    CONF_SUN_SOURCE,
    CONF_TRANSITION,
    CONF_USE_SCHEDULE,
    CONF_WEEKEND_OFF_TIME,
    DARK_BOTH,
    DARK_SUN,
    DARK_USES_LUX,
    DARK_USES_SUN,
    DEFAULT_HOLIDAY_ID,
    DEFAULT_INTERVAL,
    DEFAULT_LUX_THRESHOLD,
    DEFAULT_SUN_ELEVATION,
    DEFAULT_TRANSITION,
    DOMAIN,
    EVENT_LOGBOOK_ENTRY,
    KIND_CALENDAR,
    KIND_YEARLY,
    MODE_FADE,
    MODE_ROTATE,
    MODE_STATIC,
    MODES,
    MUSIC_DOMAIN,
    ON_OFF_DOMAINS,
    STATUS_DISABLED,
    STATUS_DONE,
    STATUS_NO_HOLIDAY,
    STATUS_ON,
    STATUS_WAITING,
    STORAGE_VERSION,
    SUBENTRY_HOLIDAY,
    THEME_AUTO,
)
from .music import music_request
from .schedule import (
    LIGHT_COLOR,
    LIGHT_DIMMABLE,
    LIGHT_TEMP,
    active_holiday,
    can_start,
    color_to_brightness_pct,
    color_to_kelvin,
    effect_assignments,
    hard_off_at,
    light_kind,
    lights_off_deadline,
    night_of,
    upcoming_holiday,
)

_LOGGER = logging.getLogger(__name__)
MEDIA_PLAYER_DOMAIN = "media_player"

EVALUATE_INTERVAL = timedelta(minutes=1)
CALENDAR_REFRESH = timedelta(minutes=15)
# A show moves its colors every few seconds. When only that position changed,
# it's written at most this often (and when Home Assistant stops).
STEP_SAVE_DELAY = timedelta(minutes=15)
# After turning the lights off, undo our own late "on" commands this long.
OFF_GUARD_SECONDS = 60
LIGHT_COMMAND_TIMEOUT = 15  # seconds
DEFAULT_HOLIDAY_NAME = "Default colors"
# Evaluations a light must stay unavailable before a repair is raised.
UNAVAILABLE_STRIKES = 2

_COLOR_ATTRS_BY_MODE: dict[str, str] = {
    ColorMode.COLOR_TEMP: ATTR_COLOR_TEMP_KELVIN,
    ColorMode.HS: ATTR_HS_COLOR,
    ColorMode.RGB: ATTR_RGB_COLOR,
    ColorMode.RGBW: ATTR_RGBW_COLOR,
    ColorMode.RGBWW: ATTR_RGBWW_COLOR,
    ColorMode.XY: ATTR_XY_COLOR,
}


@dataclass(frozen=True)
class Holiday:
    """A configured holiday."""

    id: str
    name: str
    kind: str
    data: Mapping[str, Any]
    colors: list[str]
    color_names: list[str]
    lights: list[str]
    mode: str
    interval: int
    brightness: int | None
    transition: float | None
    off_time: time | None = None
    on_duration: timedelta | None = None
    all_night: bool = False
    calendar: str | None = None
    keyword: str | None = None
    # Theme music: a playlist name or URI, or None for one found by name.
    music: str | None = None
    music_enabled: bool = True
    # Plain on/off devices turned on with the colors (never given a color):
    # the holiday's own plus the ones for every holiday night.
    on_off: list[str] = field(default_factory=list)

    def as_mapping(self) -> dict[str, Any]:
        """Mapping form used by the schedule helpers."""
        return {**self.data, "id": self.id, CONF_KIND: self.kind}


@dataclass
class _NightState:
    """Things that reset every night."""

    overridden: set[str] = field(default_factory=set)
    # Lights left out of the show tonight from the dashboard.
    left_out: set[str] = field(default_factory=set)
    # Tonight's own off time (Keep on longer / Turn off at).
    off_at: datetime | None = None
    # Tonight's brightness, speed and effect, over the holiday's own.
    tweaks: dict[str, Any] = field(default_factory=dict)
    # Theme music stopped for tonight from the dashboard.
    music_off: bool = False
    # Lights that were unavailable while the show ran.
    unavailable: set[str] = field(default_factory=set)

    def as_dict(self) -> dict[str, Any]:
        return {
            "overridden": sorted(self.overridden),
            "left_out": sorted(self.left_out),
            "off_at": self.off_at.isoformat() if self.off_at else None,
            "tweaks": self.tweaks,
            "music_off": self.music_off,
            "unavailable": sorted(self.unavailable),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> _NightState:
        off_at = dt_util.parse_datetime(data["off_at"]) if data.get("off_at") else None
        return cls(
            overridden=set(data.get("overridden") or []),
            left_out=set(data.get("left_out") or []),
            off_at=off_at,
            tweaks=dict(data.get("tweaks") or {}),
            music_off=bool(data.get("music_off")),
            unavailable=set(data.get("unavailable") or []),
        )


# Nights kept in the dashboard's history.
HISTORY_NIGHTS = 14
# "Try it now": at most this long.
TRY_MAX_MINUTES = 10


def _parse_time(value: str | None) -> time | None:
    if not value:
        return None
    return dt_util.parse_time(value)


def _parse_duration(value: Mapping[str, Any] | None) -> timedelta | None:
    if not value:
        return None
    duration = timedelta(
        days=value.get("days", 0),
        hours=value.get("hours", 0),
        minutes=value.get("minutes", 0),
        seconds=value.get("seconds", 0),
    )
    return duration or None


def _hex_to_rgb(color: str) -> list[int]:
    color = color.lstrip("#")
    return [int(color[i : i + 2], 16) for i in (0, 2, 4)]


def _shown_as(command: dict[str, Any]) -> str:
    """How a light shows its color: in color, as a white, or as a brightness."""
    if ATTR_RGB_COLOR in command:
        return "color"
    if ATTR_COLOR_TEMP_KELVIN in command:
        return f"{command[ATTR_COLOR_TEMP_KELVIN]}K white"
    if ATTR_BRIGHTNESS_PCT in command:
        return f"{command[ATTR_BRIGHTNESS_PCT]}% brightness"
    return "on"


def _on_off_list(lights: list[str], *groups: Any) -> list[str]:
    """On/off devices from the given lists, in order, once each, leaving out
    anything already shown in color (a light in the colors gets its color)."""
    return [
        e
        for e in dict.fromkeys(e for group in groups for e in (group or []))
        if e not in lights
    ]


def _service_calls(
    hass: HomeAssistant,
    service: str,
    entity_ids: list[str],
    context: Context,
    light_data: Mapping[str, Any] | None = None,
) -> list:
    """turn_on/turn_off calls for lights and switches, one per domain.

    `light_data` (such as a transition) goes only to the lights.
    """
    by_domain: dict[str, list[str]] = {}
    for entity_id in entity_ids:
        domain = entity_id.split(".", 1)[0]
        by_domain.setdefault(
            domain if domain in ON_OFF_DOMAINS else LIGHT_DOMAIN, []
        ).append(entity_id)
    calls = []
    for domain, ids in by_domain.items():
        data: dict[str, Any] = {ATTR_ENTITY_ID: ids}
        if domain == LIGHT_DOMAIN and light_data:
            data.update(light_data)
        calls.append(
            hass.services.async_call(
                domain, service, data, blocking=True, context=context
            )
        )
    return calls


@callback
def _is_light_command(event_data: Mapping[str, Any]) -> bool:
    """An on/off/toggle service call for lights or switches (or homeassistant.*)."""
    return event_data.get(ATTR_DOMAIN) in (*ON_OFF_DOMAINS, "homeassistant") and (
        event_data.get(ATTR_SERVICE) in (SERVICE_TURN_ON, SERVICE_TURN_OFF, "toggle")
    )


def _command_targets(hass: HomeAssistant, data: dict[str, Any]) -> set[str]:
    """Entity IDs a light command targets, including areas, devices and labels.

    Never raises: if Home Assistant's target helper changes, fall back to
    the entity IDs named directly in the call.
    """
    try:
        selected = target_helpers.async_extract_referenced_entity_ids(
            hass, target_helpers.TargetSelection(data)
        )
        return set(selected.referenced) | set(selected.indirectly_referenced)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Could not expand light command targets", exc_info=True)
    entity_ids = data.get(ATTR_ENTITY_ID)
    if isinstance(entity_ids, str):
        return {e.strip() for e in entity_ids.split(",")}
    if isinstance(entity_ids, list):
        return {str(e) for e in entity_ids}
    return set()


def lux_reading_dark(state: State | None, threshold: float) -> bool | None:
    """Whether a light sensor's reading is below the threshold (None: unread)."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        return float(state.state) < threshold
    except ValueError:
        return None


class HolidayLightingController:
    """Owns the lighting state machine for one config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialise from the config entry."""
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._listeners: list[Callable[[], None]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._rotation_unsub: CALLBACK_TYPE | None = None
        self._light_watch_unsub: CALLBACK_TYPE | None = None
        self._guard_unsub: Callable[[], None] | None = None
        self._step_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._rng = random.Random()

        default_lights = list(entry.options.get(CONF_DEFAULT_LIGHTS, []))
        # On/off devices for every holiday night.
        holiday_on_off = list(entry.options.get(CONF_HOLIDAY_ON_OFF) or [])
        self.holidays: dict[str, Holiday] = {}
        for subentry_id, subentry in entry.subentries.items():
            if subentry.subentry_type != SUBENTRY_HOLIDAY:
                continue
            data = subentry.data
            colors = list(data[CONF_COLORS])
            names = list(data.get(CONF_COLOR_NAMES) or colors)
            self.holidays[subentry_id] = Holiday(
                id=subentry_id,
                name=data[CONF_NAME],
                kind=data.get(CONF_KIND, KIND_YEARLY),
                data=dict(data),
                colors=colors,
                color_names=names,
                lights=list(data.get(CONF_LIGHTS) or default_lights),
                mode=data.get(CONF_MODE, MODE_ROTATE),
                interval=int(data.get(CONF_INTERVAL, DEFAULT_INTERVAL)),
                brightness=data.get(CONF_BRIGHTNESS),
                transition=data.get(CONF_TRANSITION),
                off_time=_parse_time(data.get(CONF_OFF_TIME)),
                on_duration=_parse_duration(data.get(CONF_ON_DURATION)),
                all_night=bool(data.get(CONF_ALL_NIGHT, False)),
                calendar=data.get(CONF_CALENDAR),
                keyword=(data.get(CONF_KEYWORD) or "").strip() or None,
                music=(data.get(CONF_MUSIC) or "").strip() or None,
                music_enabled=bool(data.get(CONF_MUSIC_ENABLED, True)),
                on_off=_on_off_list(
                    list(data.get(CONF_LIGHTS) or default_lights),
                    holiday_on_off,
                    data.get(CONF_ON_OFF),
                ),
            )

        options = entry.options
        # Colors and on/off devices for nights with no holiday (neither:
        # everything stays off). On/off devices alone are allowed: the
        # default lights then stay off and only those devices come on.
        self.default_holiday: Holiday | None = None
        default_colors = list(options.get(CONF_DEFAULT_COLORS) or [])
        default_on_off = list(options.get(CONF_DEFAULT_ON_OFF) or [])
        if default_colors or default_on_off:
            color_lights = default_lights if default_colors else []
            self.default_holiday = Holiday(
                id=DEFAULT_HOLIDAY_ID,
                name=DEFAULT_HOLIDAY_NAME,
                kind=DEFAULT_HOLIDAY_ID,
                data={},
                colors=default_colors,
                color_names=list(
                    options.get(CONF_DEFAULT_COLOR_NAMES) or default_colors
                ),
                lights=color_lights,
                mode=MODE_STATIC,
                interval=DEFAULT_INTERVAL,
                brightness=None,
                transition=DEFAULT_TRANSITION,
                on_off=_on_off_list(color_lights, default_on_off),
            )
        # Every light any holiday (or the default colors) can use, in order.
        self.all_lights: list[str] = list(
            dict.fromkeys(
                [
                    *default_lights,
                    *(e for h in self.holidays.values() for e in h.lights),
                ]
            )
        )
        # Every on/off device any holiday (or the default nights) can use
        # that isn't also one of the color lights above.
        self.all_on_off: list[str] = [
            e
            for e in dict.fromkeys(
                [
                    *holiday_on_off,
                    *(e for h in self.holidays.values() for e in h.on_off),
                    *(self.default_holiday.on_off if self.default_holiday else []),
                ]
            )
            if e not in self.all_lights
        ]
        # What each light is showing right now.
        self.light_colors: dict[str, dict[str, Any]] = {}
        self._light_listeners: list[Callable[[], None]] = []

        self.use_schedule: bool = options.get(CONF_USE_SCHEDULE, True)
        self.dark_source: str = options.get(CONF_DARK_SOURCE, DARK_SUN)
        self.sun_elevation: float = float(
            options.get(CONF_SUN_ELEVATION, DEFAULT_SUN_ELEVATION)
        )
        self.sun_source: str | None = options.get(CONF_SUN_SOURCE) or None
        self.lux_sensor: str | None = options.get(CONF_LUX_SENSOR)
        self.lux_threshold: float = float(
            options.get(CONF_LUX_THRESHOLD, DEFAULT_LUX_THRESHOLD)
        )
        self.on_duration = _parse_duration(options.get(CONF_ON_DURATION))
        self.off_time = _parse_time(options.get(CONF_OFF_TIME))
        self.weekend_off_time = _parse_time(options.get(CONF_WEEKEND_OFF_TIME))
        self.respect_manual: bool = options.get(CONF_RESPECT_MANUAL, True)
        # Music Assistant players for theme music; none: no music.
        self.music_players: list[str] = list(options.get(CONF_MUSIC_PLAYERS) or [])
        volume = options.get(CONF_MUSIC_VOLUME)
        self.music_volume: int | None = int(volume) if volume else None

        # Persisted state
        self.enabled = False
        self.theme = THEME_AUTO
        self.on_at: datetime | None = None
        self.done_night: date | None = None
        # Night the default colors were chosen over the holiday (button).
        self.default_night: date | None = None
        self.offset = 0
        self._snapshot: dict[str, dict[str, Any]] = {}

        # Runtime state
        self.running: Holiday | None = None
        self.status = STATUS_DISABLED
        self.night = _NightState()
        self._night_key: date | None = None
        self._calendar_active: set[str] = set()
        self._calendar_checked: tuple[date, datetime] | None = None
        # What was last written, so the minute check only writes on a change.
        self._saved: str | None = None
        # The same without the color step, and whether a later write of a
        # moved step is waiting.
        self._saved_core: str | None = None
        self._step_save_pending = False
        # The light sensor's last dark-or-not, so only a crossing re-checks.
        self._lux_dark_seen: bool | None = None
        self._our_contexts: deque[str] = deque(maxlen=64)
        self._commanded: dict[str, tuple[tuple[str, Any] | None, datetime]] = {}
        self.slow_light_commands = 0
        self.skipped_steps = 0
        self._unavailable_strikes: dict[str, int] = {}
        # The holiday whose theme music is playing, and the last problem.
        self.music_holiday: str | None = None
        self.music_error: str | None = None
        # After a restart or a settings change, speakers already playing are
        # carrying on with tonight's music; don't start it over.
        self._music_resume = True
        # The last nights: when the lights came on and went off, and what
        # went wrong (dashboard history).
        self.history: list[dict[str, Any]] = []
        # "Try it now": a holiday shown for a few minutes, then back.
        self.trial: dict[str, Any] | None = None
        self._trial_unsub: CALLBACK_TYPE | None = None

    # --- lifecycle ---------------------------------------------------------

    async def async_setup(self) -> None:
        """Load saved state and start watching the clock and sensors."""
        if stored := await self._store.async_load():
            self.enabled = stored.get("enabled", False)
            theme = stored.get("theme", THEME_AUTO)
            self.theme = theme if theme in self.holidays else THEME_AUTO
            if on_at := stored.get("on_at"):
                self.on_at = dt_util.parse_datetime(on_at)
            if done := stored.get("done_night"):
                self.done_night = date.fromisoformat(done)
            if default := stored.get("default_night"):
                self.default_night = date.fromisoformat(default)
            self.offset = stored.get("offset", 0)
            self._snapshot = stored.get("snapshot", {})
            if key := stored.get("night_key"):
                self._night_key = date.fromisoformat(key)
                night = stored.get("night") or {"overridden": stored.get("overridden")}
                self.night = _NightState.from_dict(night)
            self.history = list(stored.get("history") or [])[-HISTORY_NIGHTS:]
            # What's on disk: the first check after a start or reload then
            # writes only if something really changed.
            self._saved, self._saved_core = self._texts(stored)

        self._remove_stale_issues()
        self._unsubs.append(
            async_track_time_interval(self.hass, self._async_tick, EVALUATE_INTERVAL)
        )
        if self.lux_sensor and self.dark_source in DARK_USES_LUX:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, [self.lux_sensor], self._async_lux_changed
                )
            )

    async def async_start(self) -> None:
        """First evaluation, once Home Assistant (and the lights) are up."""
        await self.async_evaluate()

    async def async_unload(self) -> None:
        """Stop timers. Lights are left as they are; state is saved."""
        self._cancel_trial_timer()
        self._stop_rotation()
        self._stop_watching_lights()
        self._stop_guard()
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        await self._async_save(now=True)

    # --- listeners ---------------------------------------------------------

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Register an entity update callback."""
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            self._listeners.remove(listener)

        return remove

    @callback
    def async_add_light_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        """Register a per-light color sensor update callback."""
        self._light_listeners.append(listener)

        @callback
        def remove() -> None:
            self._light_listeners.remove(listener)

        return remove

    @callback
    def _notify_lights(self) -> None:
        for listener in list(self._light_listeners):
            listener()

    def light_color(self, entity_id: str) -> tuple[str, dict[str, Any] | None]:
        """("color", details), ("manual", None) or ("off", None) for a light."""
        if entity_id in self.night.overridden:
            return "manual", None
        if self.running is not None and entity_id in self.light_colors:
            return "color", self.light_colors[entity_id]
        return "off", None

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    # --- public controls ---------------------------------------------------

    async def async_set_enabled(self, enabled: bool) -> None:
        """Arm or disarm. Disarming restores the lights' previous state."""
        async with self._lock:
            await self._async_drop_trial()
            self.enabled = enabled
            if not enabled:
                await self._async_release(restore=True)
                self.done_night = None
                self.status = STATUS_DISABLED
        await self.async_evaluate()

    async def async_set_theme(self, theme: str) -> None:
        """Choose a holiday by subentry id, or THEME_AUTO."""
        self.theme = theme if theme in self.holidays else THEME_AUTO
        # Picking a theme takes over from "default colors tonight".
        self.default_night = None
        await self.async_evaluate()

    async def async_use_default_tonight(self) -> None:
        """Show the default colors instead of the holiday until tomorrow.

        Switches right away if the lights are on; otherwise tonight starts
        with the default colors. Off rules still apply.
        """
        if self.default_holiday is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_default_colors"
            )
        self.default_night = night_of(dt_util.now())
        await self.async_evaluate()

    async def async_force_on(self, holiday_id: str | None = None) -> None:
        """Turn lights on now, ignoring darkness. Off rules still apply."""
        async with self._lock:
            await self._async_drop_trial()
            self.enabled = True
            if holiday_id:
                self.theme = holiday_id
                self.default_night = None
            now = dt_util.now()
            await self._async_refresh_calendars(now)
            holiday = self._selected_holiday(now)
            if holiday is None:
                self.status = STATUS_NO_HOLIDAY
            else:
                self.done_night = None
                self.on_at = now
                self.status = STATUS_ON
                await self._async_run(holiday)
            await self._async_save()
        self._notify()

    async def async_force_off(self) -> None:
        """Turn every holiday light off and treat tonight as done."""
        # Don't wait for a color step stuck on slow lights.
        if self._step_task is not None and not self._step_task.done():
            self._step_task.cancel()
        async with self._lock:
            if self.trial is not None and not self.trial["was_on"]:
                # Only a try was on: just end it.
                await self._async_drop_trial()
                await self._async_save()
                self._notify()
                return
            await self._async_drop_trial()
            now = dt_util.now()
            await self._async_end_night(now, include_manual=True, by="button")
            # Tonight is done, even when the lights had been on since an
            # earlier night (always on without the nightly schedule).
            self.done_night = night_of(now)
            self.status = STATUS_DONE if self.enabled else STATUS_DISABLED
            await self._async_save()
        self._notify()

    async def async_advance(self) -> None:
        """Shift the effect one step."""
        async with self._lock:
            if self.running:
                self.offset += 1
                await self._async_apply(self.running)
        self._notify()

    # --- dashboard controls (1.13.0) ----------------------------------------

    def _night_now(self, now: datetime) -> None:
        if self._night_key != night_of(now):
            self._night_key = night_of(now)
            self.night = _NightState()

    async def async_set_off_tonight(
        self, off_at: datetime | None = None, *, extend_minutes: int | None = None
    ) -> None:
        """Tonight's own off time: a time, a number of minutes more, or None
        to go back to the usual rules."""
        async with self._lock:
            now = dt_util.now()
            self._night_now(now)
            if extend_minutes:
                base = self.next_off() or now
                off_at = max(base, now) + timedelta(minutes=extend_minutes)
            if off_at is not None:
                if off_at <= now:
                    raise ServiceValidationError(
                        translation_domain=DOMAIN, translation_key="off_time_passed"
                    )
                if off_at - now > timedelta(hours=24):
                    raise ServiceValidationError(
                        translation_domain=DOMAIN, translation_key="off_time_too_late"
                    )
            self.night.off_at = off_at
            if off_at is not None and self.done_night == self._night_key:
                # Turned off already: tonight isn't over after all.
                self.done_night = None
            await self._async_evaluate_locked(now)
            await self._async_save()
        self._notify()

    async def async_set_tweaks(self, tweaks: Mapping[str, Any] | None) -> None:
        """Tonight's brightness (0: the holiday's own), speed and effect;
        None goes back to the holiday's own."""
        async with self._lock:
            self._night_now(dt_util.now())
            clean: dict[str, Any] = {}
            for key, value in (tweaks or {}).items():
                if value is None:
                    continue
                if key == "brightness":
                    clean[key] = max(0, min(100, int(value)))
                elif key == "interval":
                    clean[key] = max(1, min(3600, int(value)))
                elif key == "mode" and value in MODES:
                    clean[key] = value
            self.night.tweaks = clean
            await self._async_rerun()
            await self._async_save()
        self._notify()

    async def _async_rerun(self) -> None:
        """Show the running holiday again (after tonight's changes)."""
        if self.running is None:
            return
        base = self.holiday_by_id(self.running.id)
        if base is None:
            return
        self._stop_rotation()
        self.running = None  # so _async_run doesn't treat it as the same show
        offset = self.offset
        await self._async_run(base, music=False)
        self.offset = offset

    async def async_keep_tweaks(self) -> Holiday:
        """Save tonight's brightness, speed and effect to the holiday."""
        holiday = self.running or self.shown_holiday()
        tweaks = dict(self.night.tweaks)
        if holiday is None or holiday.id not in self.holidays or not tweaks:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="nothing_to_keep"
            )
        subentry = self.entry.subentries[holiday.id]
        data = dict(subentry.data)
        if "brightness" in tweaks:
            if tweaks["brightness"]:
                data[CONF_BRIGHTNESS] = tweaks["brightness"]
            else:
                data.pop(CONF_BRIGHTNESS, None)
        if "interval" in tweaks:
            data[CONF_INTERVAL] = tweaks["interval"]
        if "mode" in tweaks:
            data[CONF_MODE] = tweaks["mode"]
        self.night.tweaks = {}
        await self._async_save()
        # Saving a holiday reloads the integration, which shows it again.
        self.hass.config_entries.async_update_subentry(self.entry, subentry, data=data)
        return holiday

    async def async_set_light(self, entity_id: str, action: str) -> None:
        """A light from the dashboard: leave it out tonight, put it back, or
        give a light changed by hand back to the show."""
        async with self._lock:
            self._night_now(dt_util.now())
            if entity_id not in self.all_lights and entity_id not in self.all_on_off:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="unknown_light"
                )
            if action == "leave_out":
                self.night.left_out.add(entity_id)
                self.light_colors.pop(entity_id, None)
                self._commanded.pop(entity_id, None)
                await self._async_restore([entity_id])
            elif action == "include":
                self.night.left_out.discard(entity_id)
            elif action == "give_back":
                self.night.overridden.discard(entity_id)
            if action in ("include", "give_back") and self.running is not None:
                if entity_id in self.running.lights:
                    self._take_snapshot([entity_id])
                    await self._async_apply(self.running)
                elif entity_id in self.running.on_off:
                    self._take_snapshot([entity_id])
                    await self._async_turn_on_plain([entity_id])
            self._notify_lights()
            await self._async_save()
        self._notify()

    async def async_music(self, action: str, volume: int | None = None) -> None:
        """Play or stop tonight's theme music, or set its volume."""
        if not self.music_players:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="no_music_players"
            )
        self._night_now(dt_util.now())
        if action == "stop":
            self.night.music_off = True
            self._stop_music()
        elif action == "play":
            holiday = self.running
            if holiday is None or holiday.id not in self.holidays:
                raise ServiceValidationError(
                    translation_domain=DOMAIN, translation_key="music_needs_lights"
                )
            self.night.music_off = False
            self.music_holiday = None
            self._music_resume = False
            self._start_music(holiday)
        elif action == "volume" and volume is not None:
            await self.hass.services.async_call(
                MEDIA_PLAYER_DOMAIN,
                "volume_set",
                {
                    ATTR_ENTITY_ID: list(self.music_players),
                    "volume_level": max(0, min(100, volume)) / 100,
                },
                blocking=True,
                context=self._context(),
            )
        await self._async_save()
        self._notify()

    async def async_try(self, holiday_id: str, minutes: int = 2) -> None:
        """Show a holiday on the lights for a few minutes, then go back."""
        holiday = self.holiday_by_id(holiday_id)
        if holiday is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_holiday",
                translation_placeholders={"holiday": holiday_id},
            )
        minutes = max(1, min(TRY_MAX_MINUTES, int(minutes)))
        async with self._lock:
            self._night_now(dt_util.now())
            if self.trial is None:
                self.trial = {
                    "was_on": self.running is not None and self.on_at is not None,
                    "overridden": sorted(self.night.overridden),
                }
            self._cancel_trial_timer()
            until = dt_util.now() + timedelta(minutes=minutes)
            self.trial.update(holiday=holiday.id, name=holiday.name, until=until)
            self.running = None
            await self._async_run(holiday, music=False)
            self._trial_unsub = async_call_later(
                self.hass, minutes * 60, self._async_trial_over
            )
        self._notify()

    async def _async_trial_over(self, _now: datetime) -> None:
        self._trial_unsub = None
        await self.async_end_trial()

    async def async_end_trial(self) -> None:
        async with self._lock:
            await self._async_drop_trial()
            await self._async_evaluate_locked(dt_util.now())
            await self._async_save()
        self._notify()

    def _cancel_trial_timer(self) -> None:
        if self._trial_unsub is not None:
            self._trial_unsub()
            self._trial_unsub = None

    async def _async_drop_trial(self) -> None:
        """End "Try it now": back to the scheduled show, or the lights as
        they were. Call with the lock held."""
        trial, self.trial = self.trial, None
        self._cancel_trial_timer()
        if trial is None:
            return
        if trial["was_on"]:
            holiday = self._selected_holiday(dt_util.now())
            self.running = None
            if holiday is not None:
                await self._async_run(holiday)
            return
        self._stop_rotation()
        self._stop_watching_lights()
        await self._async_restore(list(self._snapshot))
        self._snapshot.clear()
        self._commanded.clear()
        self.light_colors.clear()
        self.running = None
        self.offset = 0
        self._notify_lights()

    def _log_night(self, night: date, now: datetime, by: str) -> None:
        """Remember how a night went, for the dashboard's history."""
        running = self.running
        assert running is not None and self.on_at is not None
        entry = {
            "night": self._history_day(night).isoformat(),
            "holiday": running.name,
            "colors": list(running.colors),
            "on": self.on_at.isoformat(),
            "off": now.isoformat(),
            "by": by,
            "manual": sorted(self.night.overridden),
            "unavailable": sorted(self.night.unavailable),
        }
        # The same run logged again replaces itself; another run on the same
        # day (a test in the morning, then the evening) is kept as well.
        self.history = [
            h
            for h in self.history
            if (h.get("night"), h.get("on")) != (entry["night"], entry["on"])
        ]
        self.history = [*self.history, entry][-HISTORY_NIGHTS:]

    def _history_day(self, night: date) -> date:
        """The day a run is listed under in the dashboard's history.

        A night belongs to the evening it started, so lights still on after
        midnight count for the evening before. Lights turned on in the
        morning while the sun was up (a test, Turn on now, or no nightly
        schedule) belong to that day instead, not to the night before.
        """
        on_at = self.on_at
        if on_at is None:
            return night
        local = dt_util.as_local(on_at)
        if local.date() != night and self._sun_elevation_at(on_at) >= 0:
            return local.date()
        return night

    def nights_ahead(self, count: int = 21) -> list[tuple[date, Holiday | None]]:
        """What each coming night will show (tonight first)."""
        now = dt_util.now()
        tonight = night_of(now)
        result: list[tuple[date, Holiday | None]] = []
        for offset in range(count):
            day = tonight + timedelta(days=offset)
            if offset == 0 or self.theme != THEME_AUTO:
                holiday = (
                    self.shown_holiday() if offset == 0 else self._selected_holiday(now)
                )
            else:
                holiday = self.planned_for(day)
            result.append((day, holiday))
        return result

    def sunset(self) -> datetime | None:
        """Today's sunset, from your home location."""
        from astral import Observer  # noqa: PLC0415
        from astral.sun import sunset  # noqa: PLC0415

        observer = Observer(
            self.hass.config.latitude,
            self.hass.config.longitude,
            self.hass.config.elevation,
        )
        try:
            return dt_util.as_local(sunset(observer, dt_util.now().date()))
        except ValueError:  # no sunset (polar day or night)
            return None

    # --- derived info for entities ----------------------------------------

    def off_time_for(self, holiday: Holiday | None, night: date) -> time | None:
        """The hard off time that applies to a holiday on a given night."""
        if holiday is not None:
            if holiday.all_night:
                return None
            if holiday.off_time is not None:
                return holiday.off_time
        # Friday and Saturday nights
        if self.weekend_off_time is not None and night.weekday() in (4, 5):
            return self.weekend_off_time
        return self.off_time

    def planned_for(self, day: date) -> Holiday | None:
        """What the lights will show on the night of `day`.

        Calendar holidays depend on calendar events, which are only checked
        for tonight, so other nights show what the dates alone pick.
        """
        tonight = night_of(dt_util.now())
        if day == tonight and self._default_tonight(day):
            return self.default_holiday
        holidays = [
            h.as_mapping()
            for h in self.holidays.values()
            if h.kind != KIND_CALENDAR or day == tonight
        ]
        found = active_holiday(
            holidays, day, self._calendar_active if day == tonight else ()
        )
        if found:
            return self.holidays[found["id"]]
        return self.default_holiday

    def duration_for(self, holiday: Holiday | None) -> timedelta | None:
        """How long lights stay on for a holiday."""
        if holiday is not None:
            if holiday.all_night:
                return None
            if holiday.on_duration is not None:
                return holiday.on_duration
        return self.on_duration

    def deadline_for(self, holiday: Holiday | None) -> datetime | None:
        """When lights turned on for `holiday` must turn off."""
        if self.on_at is None:
            return None
        if self.night.off_at is not None and night_of(self.on_at) == self._night_key:
            return self.night.off_at
        if not self.use_schedule:
            return None
        return lights_off_deadline(
            self.on_at,
            self.duration_for(holiday),
            self.off_time_for(holiday, night_of(self.on_at)),
        )

    @property
    def deadline(self) -> datetime | None:
        """When the lights will turn off, if they are on and a limit is set."""
        return self.deadline_for(self.running)

    def shown_holiday(self) -> Holiday | None:
        """The holiday showing now, or the one picked for tonight.

        None only when there's no holiday tonight and no default colors.
        """
        return self.running or self._selected_holiday(dt_util.now())

    def _nights_ahead(self, now: datetime) -> Iterator[tuple[date, Holiday]]:
        """Each upcoming night and the holiday it would show, soonest first."""
        night = night_of(now)
        for offset in range(8):
            day = night + timedelta(days=offset)
            if offset == 0 or self.theme != THEME_AUTO:
                holiday = self._selected_holiday(now)
            else:
                holiday = self.planned_for(day)
            if holiday is not None:
                yield day, holiday

    def next_off(self) -> datetime | None:
        """When the lights next turn off, for display.

        While the lights are on, the real deadline. Otherwise the hard off
        time of the next night they will run (tonight, unless tonight is
        already done), recalculated with the duration once they turn on.
        """
        if not self.enabled:
            return None
        if self.running is not None and self.trial is None:
            return self.deadline
        now = dt_util.now()
        if self.night.off_at is not None and self.night.off_at > now:
            return self.night.off_at
        if not self.use_schedule:
            return None
        for day, holiday in self._nights_ahead(now):
            off_time = self.off_time_for(holiday, day)
            if off_time is None:
                continue
            off_at = hard_off_at(day, off_time, now.tzinfo)
            if day == night_of(now) and (self.status == STATUS_DONE or now >= off_at):
                continue
            return off_at
        return None

    def next_on(self) -> datetime | None:
        """When the lights come on tonight (or the next night they will).

        Once they are on, the time they came on. Before that, the first
        moment the sun drops below the dark threshold within that night's
        window. Unknown when it can't be predicted: a lux sensor alone, or
        no holiday for the night.
        """
        if not self.enabled:
            return None
        if self.running is not None:
            return self.on_at
        if not self.use_schedule:
            return None
        now = dt_util.now()
        night = night_of(now)
        for day, holiday in self._nights_ahead(now):
            if self.done_night == day:
                continue
            off_time = self.off_time_for(holiday, day)
            if day == night and not can_start(now, off_time):
                continue
            if off_time is None:
                window_end = datetime.combine(
                    day + timedelta(days=1), time(12), tzinfo=now.tzinfo
                )
            else:
                window_end = hard_off_at(day, off_time, now.tzinfo)
            window_start = (
                now
                if day == night
                else datetime.combine(day, time(12), tzinfo=now.tzinfo)
            )
            if (dark := self._first_dark_between(window_start, window_end)) is not None:
                return dark
        return None

    def _sun_elevation_at(self, when: datetime) -> float:
        """Calculated sun elevation at a moment (not the sun source entity)."""
        # astral directly: HA's get_astral_location helper is deprecated.
        from astral import Observer  # noqa: PLC0415
        from astral.sun import elevation  # noqa: PLC0415

        observer = Observer(
            self.hass.config.latitude,
            self.hass.config.longitude,
            self.hass.config.elevation,
        )
        return elevation(observer, when)

    def _first_dark_between(self, start: datetime, end: datetime) -> datetime | None:
        """When the sun first drops below the dark threshold, to the minute."""
        if self.dark_source not in DARK_USES_SUN:
            return None
        if start >= end:
            return None
        if self._sun_elevation_at(start) < self.sun_elevation:
            return start
        step = timedelta(minutes=10)
        below_at = None
        above_at = start
        cursor = start
        while cursor < end:
            cursor = min(cursor + step, end)
            if self._sun_elevation_at(cursor) < self.sun_elevation:
                below_at = cursor
                break
            above_at = cursor
        if below_at is None:
            return None
        while below_at - above_at > timedelta(minutes=1):
            middle = above_at + (below_at - above_at) / 2
            if self._sun_elevation_at(middle) < self.sun_elevation:
                below_at = middle
            else:
                above_at = middle
        return below_at

    def upcoming(self) -> tuple[Holiday, date] | None:
        """The next dated holiday to start, and when."""
        result = upcoming_holiday(
            [h.as_mapping() for h in self.holidays.values()], dt_util.now().date()
        )
        if result is None:
            return None
        return self.holidays[result[0]["id"]], result[1]

    def is_dark(self) -> bool:
        """Whether it is dark enough to start the lights."""
        sun_dark = lux_dark = False
        if self.dark_source in DARK_USES_SUN:
            sun_dark = self.current_sun_elevation() < self.sun_elevation
        if self.dark_source in DARK_USES_LUX and self.lux_sensor:
            state = self.hass.states.get(self.lux_sensor)
            if state and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    lux_dark = float(state.state) < self.lux_threshold
                except ValueError:
                    lux_dark = False
        if self.dark_source == DARK_BOTH:
            # An unreadable sensor never counts as dark.
            return sun_dark and lux_dark
        return sun_dark or lux_dark

    def sun_elevation_from_source(self) -> float | None:
        """Elevation from the chosen entity, or None if unset or unavailable.

        A `sun` entity (the Sun integration's sun.sun) is read from its
        elevation attribute; any other entity from its numeric state.
        """
        if not self.sun_source:
            return None
        state = self.hass.states.get(self.sun_source)
        if state is None:
            return None
        raw = (
            state.attributes.get("elevation") if state.domain == "sun" else state.state
        )
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    def current_sun_elevation(self) -> float:
        """Sun elevation now: the chosen entity, else calculated locally."""
        if (from_source := self.sun_elevation_from_source()) is not None:
            return from_source
        return self._sun_elevation_at(dt_util.now())

    def hard_off_tonight(self) -> datetime | None:
        """Tonight's hard off time, for display."""
        now = dt_util.now()
        night = night_of(now)
        holiday = self.running or self._selected_holiday(now)
        off_time = self.off_time_for(holiday, night)
        if off_time is None:
            return None
        return hard_off_at(night, off_time, now.tzinfo)

    def diagnostics(self) -> dict[str, Any]:
        """Runtime state for the diagnostics download."""
        return {
            "enabled": self.enabled,
            "status": self.status,
            "theme": self.theme,
            "running": self.running.name if self.running else None,
            "on_at": self.on_at.isoformat() if self.on_at else None,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "done_night": self.done_night.isoformat() if self.done_night else None,
            "offset": self.offset,
            "dark": self.is_dark(),
            "busy": self._lock.locked(),
            "slow_light_commands": self.slow_light_commands,
            "skipped_rotation_steps": self.skipped_steps,
            "sun_elevation": round(self.current_sun_elevation(), 2),
            "sun_source": self.sun_source,
            "sun_source_ok": self.sun_elevation_from_source() is not None,
            "calendar_active": sorted(
                self.holidays[i].name
                for i in self._calendar_active
                if i in self.holidays
            ),
            "overridden_tonight": sorted(self.night.overridden),
            "snapshot_lights": sorted(self._snapshot),
            "music_players": len(self.music_players),
            "music_playing_for": (
                self.holidays[self.music_holiday].name
                if self.music_holiday in self.holidays
                else None
            ),
            "music_error": self.music_error,
        }

    # --- evaluation --------------------------------------------------------

    async def _async_tick(self, _now: datetime) -> None:
        await self.async_evaluate()

    async def _async_lux_changed(self, event: Event) -> None:
        # A light sensor can report every few seconds; only a reading that
        # crosses the threshold can change anything, so only that re-checks.
        dark = lux_reading_dark(event.data.get("new_state"), self.lux_threshold)
        if dark == self._lux_dark_seen:
            return
        self._lux_dark_seen = dark
        if self.on_at is None:
            await self.async_evaluate()

    async def async_evaluate(self) -> None:
        """Decide what the lights should be doing right now."""
        async with self._lock:
            now = dt_util.now()
            await self._async_refresh_calendars(now)
            await self._async_evaluate_locked(now)
            self._check_repairs()
            await self._async_save()
        self._notify()

    def _default_tonight(self, night: date) -> bool:
        """Whether the default colors were chosen for this night."""
        return self.default_holiday is not None and self.default_night == night

    def _selected_holiday(self, now: datetime) -> Holiday | None:
        if self._default_tonight(night_of(now)):
            return self.default_holiday
        if self.theme != THEME_AUTO:
            return self.holidays.get(self.theme)
        # Use the night's date so New Year's Eve still counts at 00:30.
        found = active_holiday(
            [h.as_mapping() for h in self.holidays.values()],
            night_of(now),
            self._calendar_active,
        )
        if found:
            return self.holidays[found["id"]]
        return self.default_holiday

    async def _async_refresh_calendars(self, now: datetime) -> None:
        """Find calendar holidays with a matching event tonight."""
        calendar_holidays = [
            h for h in self.holidays.values() if h.kind == KIND_CALENDAR and h.calendar
        ]
        if not calendar_holidays:
            self._calendar_active = set()
            return
        night = night_of(now)
        if (
            self._calendar_checked is not None
            and self._calendar_checked[0] == night
            and now - self._calendar_checked[1] < CALENDAR_REFRESH
        ):
            return
        # Events overlapping this evening (noon to midnight).
        start = datetime.combine(night, time(12), tzinfo=now.tzinfo)
        end = datetime.combine(night + timedelta(days=1), time(0), tzinfo=now.tzinfo)
        entity_ids = sorted({h.calendar for h in calendar_holidays if h.calendar})
        try:
            async with asyncio.timeout(LIGHT_COMMAND_TIMEOUT):
                response = await self.hass.services.async_call(
                    "calendar",
                    "get_events",
                    {
                        ATTR_ENTITY_ID: entity_ids,
                        "start_date_time": start.isoformat(),
                        "end_date_time": end.isoformat(),
                    },
                    blocking=True,
                    return_response=True,
                )
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Could not read calendars %s: %s", entity_ids, err)
            if self._calendar_checked is None or self._calendar_checked[0] != night:
                # Last night's events say nothing about tonight.
                self._calendar_active = set()
            return
        active: set[str] = set()
        for holiday in calendar_holidays:
            events = (response or {}).get(holiday.calendar, {}).get("events", [])
            for event in events:
                summary = str(event.get("summary", ""))
                if holiday.keyword is None or holiday.keyword.casefold() in (
                    summary.casefold()
                ):
                    active.add(holiday.id)
                    break
        self._calendar_active = active
        self._calendar_checked = (night, now)

    async def _async_evaluate_locked(self, now: datetime) -> None:
        if self._night_key != night_of(now):
            self._night_key = night_of(now)
            self.night = _NightState()

        if self.trial is not None:
            # "Try it now" is showing; the schedule waits until it ends.
            return

        if not self.enabled:
            self.status = STATUS_DISABLED
            return

        holiday = self._selected_holiday(now)
        if holiday is None:
            if self.on_at is not None:
                await self._async_end_night(now)
            self.status = STATUS_NO_HOLIDAY
            return

        if not self.use_schedule:
            # Always on while enabled, except after "Turn off for tonight" or
            # past an off time set for tonight on the dashboard.
            night = night_of(now)
            off_at = self.night.off_at
            if off_at is not None and now >= off_at:
                if self.on_at is not None:
                    await self._async_end_night(now)
                self.status = STATUS_DONE
                return
            if self.on_at is None and self.done_night == night:
                self.status = STATUS_DONE
                return
            if self.on_at is None:
                self.on_at = now
            self.status = STATUS_ON
            if self.running is None or self.running.id != holiday.id:
                await self._async_run(holiday)
            return

        if self.on_at is not None:
            deadline = self.deadline_for(holiday)
            if (deadline is not None and now >= deadline) or (
                deadline is None and not self.is_dark()
            ):
                lit_night = night_of(self.on_at)
                await self._async_end_night(now)
                self.status = STATUS_DONE
                if lit_night == night_of(now):
                    return
                # A missed off time from an earlier night; tonight is fresh.
            else:
                if self.running is None or self.running.id != holiday.id:
                    await self._async_run(holiday)
                self.status = STATUS_ON
                return

        night = night_of(now)
        if self.night.off_at is not None:
            may_start = now < self.night.off_at
        else:
            may_start = can_start(now, self.off_time_for(holiday, night))
        if self.done_night == night or not may_start:
            self.status = STATUS_DONE
            return
        if not self.is_dark():
            self.status = STATUS_WAITING
            return

        self.on_at = now
        self.status = STATUS_ON
        await self._async_run(holiday)

    # --- driving lights ----------------------------------------------------

    def _controlled(self, holiday: Holiday) -> list[str]:
        """The holiday's lights, minus any changed by hand tonight."""
        return [
            e
            for e in holiday.lights
            if e not in self.night.overridden and e not in self.night.left_out
        ]

    def _controlled_on_off(self, holiday: Holiday) -> list[str]:
        """The holiday's on/off devices, minus any changed by hand or left out."""
        return [
            e
            for e in holiday.on_off
            if e not in self.night.overridden and e not in self.night.left_out
        ]

    def on_off_state(self, entity_id: str) -> str:
        """An on/off device for the dashboard: on, off, manual or left_out."""
        if entity_id in self.night.left_out:
            return "left_out"
        if entity_id in self.night.overridden:
            return "manual"
        state = self.hass.states.get(entity_id)
        if (
            self.running is not None
            and entity_id in self.running.on_off
            and state is not None
            and state.state == STATE_ON
        ):
            return "on"
        return "off"

    async def _async_turn_on_plain(self, entity_ids: list[str]) -> None:
        """Turn on/off devices on, as they are (no color or brightness)."""
        if not entity_ids:
            return
        await self._async_light_calls(
            _service_calls(self.hass, SERVICE_TURN_ON, entity_ids, self._context()),
            "turn on holiday devices",
        )

    def holiday_by_id(self, holiday_id: str | None) -> Holiday | None:
        if holiday_id == DEFAULT_HOLIDAY_ID:
            return self.default_holiday
        return self.holidays.get(holiday_id or "")

    def _effective(self, holiday: Holiday) -> Holiday:
        """The holiday with tonight's brightness, speed and effect."""
        tweaks = self.night.tweaks
        if not tweaks:
            return holiday
        changes: dict[str, Any] = {}
        if tweaks.get("brightness"):
            changes["brightness"] = int(tweaks["brightness"])
        if tweaks.get("interval"):
            changes["interval"] = int(tweaks["interval"])
        if tweaks.get("mode"):
            changes["mode"] = tweaks["mode"]
        return replace(holiday, **changes)

    async def _async_run(self, holiday: Holiday, *, music: bool = True) -> None:
        """Start showing a holiday (switching from another if needed)."""
        holiday = self._effective(holiday)
        self._stop_rotation()
        if self.running is not None and self.running.id != holiday.id:
            self.offset = 0
        # Lights the previous holiday used but this one doesn't go back.
        released = [
            e
            for e in self._snapshot
            if e not in holiday.lights and e not in holiday.on_off
        ]
        await self._async_restore(released)
        on_off = self._controlled_on_off(holiday)
        self._take_snapshot([*self._controlled(holiday), *on_off])
        self.running = holiday
        await self._async_apply(holiday)
        await self._async_turn_on_plain(on_off)
        # One Activity entry per light when a holiday starts (not every color step).
        for entity_id in [*self._controlled(holiday), *on_off]:
            self.hass.bus.async_fire(
                EVENT_LOGBOOK_ENTRY,
                {
                    "name": "Holiday Lighting",
                    "message": f"turned on for {holiday.name}",
                    "domain": DOMAIN,
                    "entity_id": entity_id,
                },
            )
        if music:
            self._start_music(holiday)
        if holiday.mode != MODE_STATIC and len(holiday.colors) > 1:
            self._rotation_unsub = async_track_time_interval(
                self.hass,
                self._async_rotate,
                timedelta(seconds=max(1, holiday.interval)),
            )
        self._watch_lights(holiday)

    async def _async_rotate(self, _now: datetime) -> None:
        if self._lock.locked():
            # The last step (or an evaluation) is still waiting on the lights.
            # Skip this step rather than letting steps pile up.
            self.skipped_steps += 1
            return
        self._step_task = asyncio.current_task()
        try:
            async with self._lock:
                if self.running is None:
                    return
                self.offset += 1
                await self._async_apply(self.running)
        finally:
            self._step_task = None

    def _guard_off(self, lights: list[str], off_context: Context) -> None:
        """For a minute, undo our own late "on" commands after turning off.

        A color step that timed out can still reach a slow light after the
        lights were turned off. That state change carries one of our
        contexts, so turn the light back off. Anything else turning a light
        on (a person, an automation) is left alone.
        """
        self._stop_guard()

        async def _late_on(event: Event) -> None:
            new_state = event.data.get("new_state")
            if (
                new_state is None
                or new_state.state != STATE_ON
                or new_state.context.id not in self._our_contexts
                or new_state.context.id == off_context.id
            ):
                return
            _LOGGER.debug(
                "A late command turned %s back on; turning it off",
                event.data["entity_id"],
            )
            domain = event.data["entity_id"].split(".", 1)[0]
            await self.hass.services.async_call(
                domain if domain in ON_OFF_DOMAINS else LIGHT_DOMAIN,
                SERVICE_TURN_OFF,
                {ATTR_ENTITY_ID: event.data["entity_id"]},
                blocking=False,
                context=off_context,
            )

        @callback
        def _guard_over(_now: datetime) -> None:
            # A callback: a plain function here would run in a worker thread.
            self._stop_guard()

        unsub_state = async_track_state_change_event(self.hass, lights, _late_on)
        unsub_timer = async_call_later(self.hass, OFF_GUARD_SECONDS, _guard_over)

        def stop() -> None:
            unsub_state()
            unsub_timer()

        self._guard_unsub = stop

    def _stop_guard(self) -> None:
        if self._guard_unsub is not None:
            self._guard_unsub()
            self._guard_unsub = None

    def _stop_rotation(self) -> None:
        if self._rotation_unsub:
            self._rotation_unsub()
            self._rotation_unsub = None

    def _context(self) -> Context:
        context = Context()
        self._our_contexts.append(context.id)
        return context

    async def _async_apply(self, holiday: Holiday) -> None:
        lights = self._controlled(holiday)
        assignments = effect_assignments(
            holiday.mode, lights, holiday.colors, self.offset, self._rng
        )
        transition = holiday.transition
        if holiday.mode == MODE_FADE:
            # Blend across the whole step.
            transition = float(max(1, holiday.interval))
        context = self._context()
        now = dt_util.utcnow()
        # Group lights that get the exact same command into one call.
        commands: dict[tuple, list[str]] = {}
        names = dict(zip(holiday.colors, holiday.color_names, strict=False))
        for color, entity_ids in assignments.items():
            rgb = _hex_to_rgb(color)
            for entity_id in entity_ids:
                key, expected = self._command_for(entity_id, rgb, holiday)
                commands.setdefault(key, []).append(entity_id)
                self._commanded[entity_id] = (expected, now)
                self.light_colors[entity_id] = {
                    "name": names.get(color, color),
                    "hex": color,
                    "rgb_color": rgb,
                    "shown_as": _shown_as(dict(key)),
                    "holiday": holiday.name,
                }
        self._notify_lights()
        calls = []
        for key, entity_ids in commands.items():
            data: dict[str, Any] = {
                ATTR_ENTITY_ID: entity_ids,
                **{k: list(v) if isinstance(v, tuple) else v for k, v in key},
            }
            if transition:
                data[ATTR_TRANSITION] = transition
            calls.append(
                self.hass.services.async_call(
                    LIGHT_DOMAIN, SERVICE_TURN_ON, data, blocking=True, context=context
                )
            )
        await self._async_light_calls(calls, "set holiday colors")

    async def _async_light_calls(self, calls: list, what: str) -> None:
        """Run light service calls together, without waiting forever.

        A slow or unresponsive light must not hold the controller (and the
        off-time check behind it) hostage.
        """
        if not calls:
            return
        try:
            async with asyncio.timeout(LIGHT_COMMAND_TIMEOUT):
                results = await asyncio.gather(*calls, return_exceptions=True)
        except TimeoutError:
            self.slow_light_commands += 1
            _LOGGER.warning(
                "Lights took longer than %ss to %s; carrying on",
                LIGHT_COMMAND_TIMEOUT,
                what,
            )
            return
        for result in results:
            if isinstance(result, Exception):
                _LOGGER.warning("Failed to %s: %s", what, result)

    def light_kind(self, entity_id: str) -> str:
        """Whether a light shows color, color temperature, brightness or on/off."""
        state = self.hass.states.get(entity_id)
        modes = state.attributes.get(ATTR_SUPPORTED_COLOR_MODES) if state else None
        return light_kind(modes)

    def _command_for(
        self, entity_id: str, rgb: list[int], holiday: Holiday
    ) -> tuple[tuple, tuple[str, Any] | None]:
        """The turn_on data for one light, and what it should report back."""
        kind = self.light_kind(entity_id)
        data: dict[str, Any] = {}
        expected: tuple[str, Any] | None
        if kind == LIGHT_COLOR:
            data[ATTR_RGB_COLOR] = rgb
            expected = ("rgb", rgb)
        elif kind == LIGHT_TEMP:
            kelvin = color_to_kelvin(rgb)
            state = self.hass.states.get(entity_id)
            if state is not None:
                low = state.attributes.get("min_color_temp_kelvin")
                high = state.attributes.get("max_color_temp_kelvin")
                if low:
                    kelvin = max(kelvin, int(low))
                if high:
                    kelvin = min(kelvin, int(high))
            data[ATTR_COLOR_TEMP_KELVIN] = kelvin
            expected = ("kelvin", kelvin)
        elif kind == LIGHT_DIMMABLE:
            data[ATTR_BRIGHTNESS_PCT] = color_to_brightness_pct(
                rgb, holiday.brightness or 100
            )
            expected = None
        else:
            expected = None
        if holiday.brightness and kind in (LIGHT_COLOR, LIGHT_TEMP):
            data[ATTR_BRIGHTNESS_PCT] = holiday.brightness
        key = tuple(
            sorted((k, tuple(v) if isinstance(v, list) else v) for k, v in data.items())
        )
        return key, expected

    async def _async_end_night(
        self, now: datetime, *, include_manual: bool = False, by: str = "schedule"
    ) -> None:
        """Schedule finished: turn lights off and wait for tomorrow.

        The schedule leaves lights someone changed by hand alone; the
        "Turn off for tonight" button turns off every holiday light.
        """
        self._stop_rotation()
        self._stop_watching_lights()
        lights = list(self._snapshot)
        if self.running:
            pool = (
                [*self.running.lights, *self.running.on_off]
                if include_manual
                else [
                    *self._controlled(self.running),
                    *self._controlled_on_off(self.running),
                ]
            )
            lights.extend(e for e in pool if e not in lights)
        if not include_manual:
            lights = [e for e in lights if e not in self.night.overridden]
        if lights:
            off_context = self._context()
            self._guard_off(lights, off_context)
            light_data: dict[str, Any] = {}
            if self.running and self.running.transition:
                light_data[ATTR_TRANSITION] = self.running.transition
            await self._async_light_calls(
                _service_calls(
                    self.hass, SERVICE_TURN_OFF, lights, off_context, light_data
                ),
                "turn off holiday lights",
            )
        # The night the lights were on is done, which may be an earlier
        # night than now if Home Assistant missed the off time.
        lit_night = night_of(self.on_at) if self.on_at else night_of(now)
        if self.running is not None and self.on_at is not None:
            self._log_night(lit_night, now, by)
        self._stop_music()
        self._snapshot.clear()
        self._commanded.clear()
        self.light_colors.clear()
        self.running = None
        self.on_at = None
        self.offset = 0
        self.done_night = lit_night
        self._notify_lights()

    async def _async_release(self, restore: bool) -> None:
        """Stop and put lights back the way they were."""
        self._stop_rotation()
        self._stop_watching_lights()
        if restore:
            await self._async_restore(list(self._snapshot))
        self._stop_music()
        self._snapshot.clear()
        self._commanded.clear()
        self.light_colors.clear()
        self.night.overridden.clear()
        self.running = None
        self.on_at = None
        self.offset = 0
        self._notify_lights()

    # --- theme music -------------------------------------------------------

    @callback
    def _start_music(self, holiday: Holiday) -> None:
        """Play the holiday's theme music while its lights are on.

        Runs in the background so the lights never wait on the speakers.
        Nothing happens without players, or for a holiday with music off
        (the default colors never play music).
        """
        wanted = (
            self.music_players
            and holiday.music_enabled
            and holiday.id in self.holidays
            and not self.night.music_off
        )
        if not wanted:
            self._stop_music()
            return
        if self.music_holiday == holiday.id:
            return
        self.music_holiday = holiday.id
        resume, self._music_resume = self._music_resume, False
        if resume and all(
            (state := self.hass.states.get(player)) is not None
            and state.state == "playing"
            for player in self.music_players
        ):
            return
        self.entry.async_create_background_task(
            self.hass, self._async_play_music(holiday), f"{DOMAIN} theme music"
        )

    async def _async_play_music(self, holiday: Holiday) -> None:
        if not self.hass.services.has_service(MUSIC_DOMAIN, "play_media"):
            self.music_error = "Music Assistant isn't set up"
            _LOGGER.warning(
                "Can't play theme music for %s: Music Assistant isn't set up",
                holiday.name,
            )
            return
        media_id, media_type = music_request(holiday.name, holiday.music)
        players = list(self.music_players)
        context = self._context()
        try:
            if self.music_volume is not None:
                await self.hass.services.async_call(
                    MEDIA_PLAYER_DOMAIN,
                    "volume_set",
                    {
                        ATTR_ENTITY_ID: players,
                        "volume_level": self.music_volume / 100,
                    },
                    blocking=True,
                    context=context,
                )
            data: dict[str, Any] = {
                ATTR_ENTITY_ID: players,
                "media_id": media_id,
                "enqueue": "replace",
            }
            if media_type:
                data["media_type"] = media_type
            await self.hass.services.async_call(
                MUSIC_DOMAIN, "play_media", data, blocking=True, context=context
            )
            # Loop the playlist for as long as the lights are on.
            await self.hass.services.async_call(
                MEDIA_PLAYER_DOMAIN,
                "repeat_set",
                {ATTR_ENTITY_ID: players, "repeat": "all"},
                blocking=True,
                context=context,
            )
        except Exception as err:  # noqa: BLE001 - a speaker must never stop the lights
            self.music_error = f"{media_id}: {err}"
            _LOGGER.warning(
                "Couldn't play theme music %s for %s: %s", media_id, holiday.name, err
            )
            return
        self.music_error = None

    @callback
    def _stop_music(self) -> None:
        """Stop the theme music this integration started."""
        if self.music_holiday is None:
            return
        self.music_holiday = None
        if not self.music_players:
            return
        self.entry.async_create_background_task(
            self.hass, self._async_stop_music(), f"{DOMAIN} stop theme music"
        )

    async def _async_stop_music(self) -> None:
        try:
            await self.hass.services.async_call(
                MEDIA_PLAYER_DOMAIN,
                "media_stop",
                {ATTR_ENTITY_ID: list(self.music_players)},
                blocking=True,
                context=self._context(),
            )
        except Exception as err:  # noqa: BLE001 - a speaker must never stop the lights
            _LOGGER.warning("Couldn't stop the theme music: %s", err)

    def _take_snapshot(self, entity_ids: list[str]) -> None:
        for entity_id in entity_ids:
            if entity_id in self._snapshot:
                continue
            state = self.hass.states.get(entity_id)
            if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                continue
            saved: dict[str, Any] = {"on": state.state == STATE_ON}
            if saved["on"]:
                if (brightness := state.attributes.get(ATTR_BRIGHTNESS)) is not None:
                    saved[ATTR_BRIGHTNESS] = brightness
                mode = state.attributes.get(ATTR_COLOR_MODE)
                attr = _COLOR_ATTRS_BY_MODE.get(mode) if mode else None
                if attr and (value := state.attributes.get(attr)) is not None:
                    saved[attr] = list(value) if isinstance(value, tuple) else value
            self._snapshot[entity_id] = saved

    async def _async_restore(self, entity_ids: list[str]) -> None:
        context = self._context()
        calls = []
        for entity_id in entity_ids:
            saved = self._snapshot.pop(entity_id, None)
            if saved is None:
                continue
            domain = entity_id.split(".", 1)[0]
            if domain not in ON_OFF_DOMAINS:
                domain = LIGHT_DOMAIN
            if not saved.get("on") or domain != LIGHT_DOMAIN:
                # Off, or a switch that was on: just put it back on or off.
                calls.append(
                    self.hass.services.async_call(
                        domain,
                        SERVICE_TURN_ON if saved.get("on") else SERVICE_TURN_OFF,
                        {ATTR_ENTITY_ID: entity_id},
                        blocking=True,
                        context=context,
                    )
                )
                continue
            data = {k: v for k, v in saved.items() if k != "on"}
            data[ATTR_ENTITY_ID] = entity_id
            calls.append(
                self.hass.services.async_call(
                    LIGHT_DOMAIN, SERVICE_TURN_ON, data, blocking=True, context=context
                )
            )
        await self._async_light_calls(calls, "restore lights")

    # --- manual changes ----------------------------------------------------

    def _watch_lights(self, holiday: Holiday) -> None:
        self._stop_watching_lights()
        if not self.respect_manual or not (holiday.lights or holiday.on_off):
            return
        self._light_watch_unsub = self.hass.bus.async_listen(
            EVENT_CALL_SERVICE,
            self._async_light_command,
            event_filter=_is_light_command,
        )

    def _stop_watching_lights(self) -> None:
        if self._light_watch_unsub:
            self._light_watch_unsub()
            self._light_watch_unsub = None

    @callback
    def _async_light_command(self, event: Event) -> None:
        """Leave a light alone for the night if someone else commands it.

        Only light service calls made by something other than this
        integration count: the app, an automation, a remote, a voice
        assistant. Reported colors are not compared, since slow lights
        often report an older color long after a command.
        """
        holiday = self.running
        if holiday is None or event.context.id in self._our_contexts:
            return
        targets = _command_targets(
            self.hass, dict(event.data.get(ATTR_SERVICE_DATA) or {})
        )
        changed = [
            entity_id
            for entity_id in [*holiday.lights, *holiday.on_off]
            if entity_id in targets and entity_id not in self.night.overridden
        ]
        if not changed:
            return
        _LOGGER.info(
            "%s changed by %s.%s; leaving it alone until tomorrow",
            ", ".join(changed),
            event.data[ATTR_DOMAIN],
            event.data[ATTR_SERVICE],
        )
        for entity_id in changed:
            self.night.overridden.add(entity_id)
            # They own it now: don't restore or turn it off later.
            self._snapshot.pop(entity_id, None)
            self._commanded.pop(entity_id, None)
        self._notify_lights()
        self._notify()
        self.entry.async_create_task(self.hass, self._async_save())

    # --- repairs -----------------------------------------------------------

    def _check_repairs(self) -> None:
        """Raise or clear issues for the holiday that is running."""
        holiday = self.running
        if holiday is None:
            return
        unavailable: list[str] = []
        for entity_id in [*holiday.lights, *holiday.on_off]:
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                strikes = self._unavailable_strikes.get(entity_id, 0) + 1
                self._unavailable_strikes[entity_id] = strikes
                if strikes >= UNAVAILABLE_STRIKES:
                    unavailable.append(entity_id)
                    self.night.unavailable.add(entity_id)
                continue
            self._unavailable_strikes.pop(entity_id, None)
        self._set_issue("lights_unavailable", holiday, unavailable)

    def _set_issue(self, key: str, holiday: Holiday, lights: list[str]) -> None:
        issue_id = f"{key}_{holiday.id}"
        if not lights:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=key,
            translation_placeholders={
                "holiday": holiday.name,
                "lights": ", ".join(lights),
            },
        )

    def _remove_stale_issues(self) -> None:
        """Drop issues for holidays that no longer exist."""
        registry = ir.async_get(self.hass)
        for domain, issue_id in list(registry.issues):
            if domain != DOMAIN:
                continue
            holiday_id = issue_id.rsplit("_", 1)[-1]
            # "no_color" issues came from 1.4 and earlier: those lights are
            # handled now, so the issue no longer applies.
            if holiday_id not in self.holidays or issue_id.startswith("no_color_"):
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    # --- storage -----------------------------------------------------------

    async def _async_save(self, *, now: bool = False) -> None:
        payload = self._payload()
        # The minute check saves every time; most minutes nothing changed.
        text, core = self._texts(payload)
        if text == self._saved:
            return
        if core == self._saved_core and not now:
            # Only the show's color step moved (every few seconds during a
            # show): write it later instead of every minute.
            if not self._step_save_pending:
                self._step_save_pending = True
                self._store.async_delay_save(
                    self._delayed_payload, STEP_SAVE_DELAY.total_seconds()
                )
            return
        # Writing now also drops a waiting later write.
        await self._store.async_save(payload)
        self._step_save_pending = False
        self._saved, self._saved_core = text, core

    @callback
    def _delayed_payload(self) -> dict[str, Any]:
        """What a waiting later write saves: everything as it is then."""
        payload = self._payload()
        self._step_save_pending = False
        self._saved, self._saved_core = self._texts(payload)
        return payload

    @staticmethod
    def _texts(payload: dict[str, Any]) -> tuple[str, str]:
        """The payload as text, with and without the color step."""
        core = {key: value for key, value in payload.items() if key != "offset"}
        return (
            json.dumps(payload, sort_keys=True, default=str),
            json.dumps(core, sort_keys=True, default=str),
        )

    def _payload(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "theme": self.theme,
            "on_at": self.on_at.isoformat() if self.on_at else None,
            "done_night": self.done_night.isoformat() if self.done_night else None,
            "default_night": (
                self.default_night.isoformat() if self.default_night else None
            ),
            "offset": self.offset,
            "snapshot": self._snapshot,
            "night_key": self._night_key.isoformat() if self._night_key else None,
            "overridden": sorted(self.night.overridden),
            "night": self.night.as_dict(),
            "history": self.history[-HISTORY_NIGHTS:],
        }
