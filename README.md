<p align="center">
  <img src="https://raw.githubusercontent.com/bisman-automations/ha-holiday-lighting/main/custom_components/holiday_lighting/brand/icon.png" alt="Holiday Lighting icon" width="128">
</p>

# Holiday Lighting

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.8%2B-blue.svg)](https://www.home-assistant.io/)
[![GitHub Release](https://img.shields.io/github/v/release/bisman-automations/ha-holiday-lighting)](https://github.com/bisman-automations/ha-holiday-lighting/releases)
[![Test](https://github.com/bisman-automations/ha-holiday-lighting/actions/workflows/test.yml/badge.svg)](https://github.com/bisman-automations/ha-holiday-lighting/actions/workflows/test.yml)
[![Validate](https://github.com/bisman-automations/ha-holiday-lighting/actions/workflows/validate.yml/badge.svg)](https://github.com/bisman-automations/ha-holiday-lighting/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/bisman-automations/ha-holiday-lighting)](LICENSE)

Home Assistant integration to create holiday color themes and rotate them across your existing lights.

- **Any holiday or event.** Same dates every year, a weekday rule like "4th Thursday of November", days around Easter, a one-time event, or whenever a calendar has a matching event (game days!). Start from presets or build your own.
- **Effects.** Chase colors down your lights, cycle or fade the whole house through them together, twinkle randomly, or hold them static.
- **Runs itself every night.** Lights come on when it gets dark (sun elevation, an illuminance sensor, or either), stay on for a set time, and turn off at a hard off time, whichever comes first. Holidays can set their own schedule, and Friday and Saturday can have a later off time.
- **Plays nice.** If someone changes a light from the app, an automation, a remote, or a voice assistant, it's left alone for the rest of the night. Turning holiday lighting off restores each light's previous state.
- **Plugs and plain lights too.** A Christmas tree outlet or a porch lamp can come on and go off with a holiday's lights without getting a color.
- **Default colors for every other night.** Pick colors (like white) to show on nights with no holiday, on the same schedule.
- **A schedule calendar.** See what will light up on any night in Home Assistant's Calendar.
- **See every light.** A sensor for each light shows the color it's displaying right now.
- **Works with any light.** Color bulbs show the colors; white and color-temperature bulbs follow along with matching brightness or warm and cool whites.
- **Tells you when something's wrong.** Repairs flag lights that have gone unavailable.

## Installation

Requires **Home Assistant 2026.8 or newer**.

### Marketplace (Home Assistant 2026.11 and newer, recommended)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=bisman-automations&repository=ha-holiday-lighting&category=integration)

1. Open the Marketplace and search for **Holiday Lighting**, or select the button above to open this repository in the Marketplace.
2. Download **Holiday Lighting** and restart Home Assistant.

New versions show up under **Settings > Updates**. Already installed Holiday Lighting with
HACS? There's nothing to do: Home Assistant moves it into the Marketplace the
first time it starts on 2026.11.

### HACS (Home Assistant 2026.10 and older)

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bisman-automations&repository=ha-holiday-lighting&category=integration)

1. Open HACS and search for **Holiday Lighting**, or select the button above to open this repository in HACS.
2. Download **Holiday Lighting** and restart Home Assistant.

### Custom repository

If **Holiday Lighting** does not appear in search:

1. In HACS open the menu, choose **Custom repositories**, and add `https://github.com/bisman-automations/ha-holiday-lighting` as an **Integration**.
2. Download **Holiday Lighting** and restart Home Assistant.

### Manual

Download `holiday_lighting.zip` from the [latest release](https://github.com/bisman-automations/ha-holiday-lighting/releases/latest), unzip it into `config/custom_components/holiday_lighting/`, and restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up Holiday Lighting.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=holiday_lighting)

Or go to **Settings → Devices & services → Add integration → Holiday Lighting**.

1. **Default lights and starter holidays.** Pick the lights to use, in order, and any presets to add.
2. **Nightly schedule.**

| Setting | What it does |
| --- | --- |
| Use nightly schedule | Off: lights run whenever the **Enabled** switch is on, and darkness and the off times aren't used. The sidebar page's **Off tonight at** and **Turn off for tonight** still work until the next night. |
| Dark detection | Sun elevation, illuminance sensor, either, or both. With **either**, one of them is enough: the lights start when the sun is low *or* the sensor reads dark. With **both**, the sun must be low *and* the sensor must read dark; a sensor that isn't reporting never counts as dark. |
| Sun elevation threshold | Dark when the sun is below this angle (default −2°, just after sunset; civil dusk is −6°). |
| Sun elevation source | Optional. Read the elevation from the Sun integration (`sun.sun`) or any sensor reporting degrees. Empty calculates it from your home location. If the entity is unavailable, the calculation is used instead. |
| Illuminance sensor / threshold | Dark when the sensor reads below the threshold. |
| Stay on for | How long after turning on the lights stay on (default 5 hours). |
| Hard off time | Lights turn off at this time even if the duration hasn't passed (default 11:00 PM). A time before noon means after midnight, e.g. 1:00 AM. |
| Weekend hard off time | Optional later off time for Friday and Saturday nights. |
| Respect manual changes | On (default): a light someone changes through Home Assistant (the app, an automation, a remote, a voice assistant) is left alone until tomorrow. Changes made outside Home Assistant, like a bulb's own app, aren't detected. **Turn off for tonight** still turns off every holiday light. |

The lights turn off at whichever comes first, the duration or the hard off time, and stay off until the next evening. Darkness only *starts* the lights, so your own lights brightening a lux sensor won't turn them off early. With neither limit set, they turn off when it's light again.

### Holidays

On the integration page, use **Add holiday** to add more holidays, or the ⋮ menu on a holiday to edit or delete it. Start from a preset, or choose **Custom** and pick how the dates work:

| Dates | Example |
| --- | --- |
| Same dates every year | `12-01` to `12-26`. Ranges can wrap the new year (`12-31` to `01-01`). |
| Weekday rule | 4th Thursday of November, last Monday of May. Add days before and after. |
| Relative to Easter | A number of days from Easter Sunday (e.g. 49 for Pentecost), plus days before and after. Calculated every year. |
| Relative to Advent | A number of days from the First Sunday of Advent (e.g. -7 for Christ the King), plus days before and after, or through Christmas Eve. Calculated every year. |
| One-time event | A start and end date with a year, e.g. a party or graduation. |
| Calendar | Any night a calendar has an event, optionally only events whose title contains a keyword (e.g. `Bison`). |

Presets: New Year's, Presidents' Day, Valentine's Day, St. Patrick's Day, Easter, Earth Day, Cinco de Mayo, Mother's Day, Memorial Day, Month of the Sacred Heart of Jesus, Father's Day, Juneteenth, Independence Day, Labor Day, Patriot Day, Halloween, Día de los Muertos, Veterans Day, Thanksgiving, Christmas, and Kwanzaa.

Catholic feast days and seasons: Epiphany, Mardi Gras, St. Joseph, Annunciation, Palm Sunday, Divine Mercy Sunday, Ascension (Sunday), Pentecost, Trinity Sunday, Corpus Christi (Sunday), Feast of the Sacred Heart, Immaculate Heart of Mary, Assumption of Mary, All Saints' Day, All Souls' Day, Christ the King, Advent (through Christmas Eve), Gaudete Sunday, Saint Nicholas, Immaculate Conception, and Our Lady of Guadalupe.

Ascension and Corpus Christi use the Sunday observance. For Thursday, edit the holiday's days from Easter to 39 or 60.

Moving holidays and feasts are calculated for each year.

Holidays on the lunar or Hebrew calendars (Lunar New Year, Hanukkah, Diwali, Ramadan) aren't presets yet. Add them as a one-time event each year, or as a calendar holiday using a holiday calendar.

Every holiday also has:

| Field | Notes |
| --- | --- |
| Colors | Add as many as you like with the color picker, each with an optional name. To match a color exactly, type its code in **Color code** instead: a hex code such as `#FFB46B` or red, green and blue numbers such as `255, 180, 107`. A code is used instead of the picker. Drag to reorder. |
| Lights | Drag to reorder; chase moves colors down the list in this order. Empty uses the default lights. |
| Also turn on | Switches and lights turned on as they are, with no colors, like a Christmas tree outlet. They come on and go off with this holiday's lights. See [Plugs and plain lights](#plugs-and-plain-lights). |
| Mode | **Chase**: colors move one light each step. **Whole-house cycle**: every light shows the same color, stepping through the list. **Whole-house fade**: like cycle, fading slowly into each color over the interval. **Twinkle**: lights pick random colors each step. **Static**: colors stay put. |
| Rotation interval | Seconds between steps. |
| Brightness | Optional; empty keeps each light's brightness. |
| Transition | Seconds to fade between colors. |
| Schedule for this holiday | Optional: stay on all night, or a different duration or hard off time (e.g. New Year's Eve until 1:00 AM). |

**Which holiday shows?** A calendar holiday with a matching event tonight wins. Otherwise, when date ranges overlap, the one that ends first wins, then the shorter one. A feast day inside a season takes over for its day, and a season that runs into a holiday finishes first: Advent runs through Christmas Eve, then Christmas takes over. Calendars are checked for events between noon and midnight, every 15 minutes.

## Entities

| Entity | Purpose |
| --- | --- |
| `switch.holiday_lighting_enabled` | Arms the nightly schedule. Turning it off restores your lights. |
| `select.holiday_lighting_theme` | **Auto** follows the calendar, or pick a holiday to force it. |
| `sensor.holiday_lighting_status` | `disabled`, `waiting_for_dark`, `on`, `done_for_tonight`, `no_holiday`. Attributes include lights changed by hand tonight. |
| `sensor.holiday_lighting_active_holiday` | The holiday showing now, or the one picked for tonight (`Default colors` on nights with no holiday, or `No holiday` if default colors aren't set). Attributes: colors, lights, `on_off` (the plugs and plain lights turned on with them), `showing` (whether the lights are on for it), and the next holiday. |
| `sensor.holiday_lighting_lights_on_at` | When the lights come on tonight. Once they're on, the time they came on. Before that, the time the sun drops below the dark threshold (sun elevation), calculated ahead. After they turn off, the next night's time. Unknown with a lux sensor alone (its brightness can't be predicted), when there's no holiday for the night, or when holiday lighting is disabled. |
| `sensor.holiday_lighting_lights_off_at` | When the lights turn off next. Before dark, tonight's off time; once the lights are on, recalculated with the on duration; after they turn off, the next night's off time. Unknown only when holiday lighting is disabled, the schedule is off, or the holiday stays on all night. |
| `sensor.holiday_lighting_<light>_color` | One per light: the color it's showing now (e.g. `Orange`), `Off`, or `Manual` if changed by hand. Attributes: hex, RGB, how it's shown, and the holiday. |
| `calendar.holiday_lighting_schedule` | What each night will show. See [Schedule calendar](#schedule-calendar). |
| `button.holiday_lighting_turn_on_now` | Turn on now, ignoring darkness. Off rules still apply. |
| `button.holiday_lighting_next_colors` | Move the colors forward one step. |
| `button.holiday_lighting_turn_off_for_tonight` | Turn off and stay off for the rest of tonight. |
| `button.holiday_lighting_use_default_colors_tonight` | Show the default colors instead of tonight's holiday. Switches right away if the lights are on; otherwise tonight starts with them. The sensors and calendar show the default colors for tonight, then go back to the holiday the next day (from noon). Picking a theme cancels it. Unavailable if no default colors are set. |

## Services

| Service | Description |
| --- | --- |
| `holiday_lighting.start` | Turn on now, ignoring darkness. Optional `holiday` name. Off rules still apply. |
| `holiday_lighting.stop` | Turn off and stay off for the rest of tonight. |
| `holiday_lighting.advance` | Move the rotation forward one step. |

## Activity

When a holiday turns lights on, each light gets an entry in Home Assistant's Activity, such as "Holiday Lighting turned on for Halloween". Color steps aren't logged, so Activity doesn't fill up during a show. Turning lights off isn't logged.

## Schedule calendar

`calendar.holiday_lighting_schedule` shows what will light up each night, using the same rules that pick the lights, so overlaps are already resolved. For example, Advent runs through Christmas Eve, broken up by Immaculate Conception and Gaudete Sunday. Each event is titled `Holiday Lights: <holiday>`, or `Holiday Lights for Tonight: <holiday>` for the event covering tonight. Its details list the colors, effect, off time, and number of lights. Nights with no holiday show **Default colors** if you've set them, or nothing if not.

Find it in the **Calendar** panel in the sidebar, or add a Calendar card to a dashboard. Calendar holidays only appear for tonight, since they depend on events that are checked each evening. A theme picked with the Theme select isn't shown; the calendar shows the automatic schedule.

## Plugs and plain lights

Some things should just be on while the holiday lights are: a Christmas tree on a smart plug, an inflatable, a porch lamp. Pick them under **Also turn on**. They're never given a color: switches are switched on, and lights are turned on as they are, keeping their own color and brightness.

There are three places to pick them:

| Where | When they come on |
| --- | --- |
| A holiday's **Also turn on** | Only with that holiday, like the tree for Advent and Christmas. |
| Settings: **Also turn on, every holiday night** | With every holiday, along with each holiday's own. |
| Settings: **Also turn on, on default nights** | On nights with no holiday, with the default colors. This works without default colors too: then only these come on. |

They follow the same schedule as the colors: on when it gets dark, off at the off time. **Turn on now**, **Turn off for tonight** and **Try on the lights** include them. If someone switches one by hand, it's left alone for the rest of the night, and turning **Enabled** off puts each one back the way it was. A light that's also in a holiday's colors gets its color that night, not just turned on.

The sidebar page lists them under the bulbs, under **Also turned on**. Tap one to leave it out tonight or give it back to the show. The Active holiday sensor lists them in its `on_off` attribute, and the schedule calendar counts them.

## Default colors

In the integration's settings, **Default colors** are shown on your default lights on nights with no holiday, on the same dark-to-off schedule. For example, pick white to light the front of the house every night, with holidays taking over on their dates. Leave it empty to keep the lights off on non-holiday nights. The Active holiday sensor shows **Default colors** while they're on.

## Theme music

Holiday Lighting can play music for the holiday on [Music Assistant](https://www.home-assistant.io/integrations/music_assistant/) speakers while the lights are on.

1. In **Configure**, pick the **Theme music speakers**. Only Music Assistant players are offered. Leave it empty for no music.
2. Optionally set a **Theme music volume**. The speakers are set to it each time the music starts; leave it empty to keep their volume.

When a holiday's lights turn on, its music starts on those speakers and repeats until the lights turn off. If the holiday changes during the evening, the music changes with it. Next colors doesn't restart it. The default colors don't play music. After Home Assistant restarts, or you save a setting, speakers that are still playing carry on rather than starting the music over.

Each holiday's **Theme music** section (collapsed on its form) chooses what plays:

- **Music to play** left empty: a playlist found by the holiday's name, for example *Halloween music*, from the music providers in Music Assistant.
- A playlist name, such as *Spooky Hits*: that playlist.
- A Music Assistant link, such as `library://playlist/12` or a provider's playlist link: exactly that.
- **Play theme music** off: that holiday stays quiet.

The lights never wait on the speakers. If Music Assistant isn't set up, or can't find the music, the lights carry on and the reason is logged and shown in the diagnostics (`music_error`). Speakers that another integration limits, such as Media Mgmt's rules or quiet times, follow those rules.

## Lights without color

Every light in a holiday does something it can show:

| Light | What it shows |
| --- | --- |
| Color | The holiday colors. |
| Color temperature | A matching white: warm for reds, oranges, golds, and pinks; neutral for whites and greens; cool for blues and purples. |
| Dimmable white | A brightness for each color (white brightest, blue dimmest), so chase and cycle still visibly move. |
| On/off | On. |

The Active holiday sensor lists these under **Lights shown in white**.

## Light color sensors and history

Each light's color sensor changes on every color step. With a short rotation interval, that's frequent, so the details (hex, RGB, holiday) are kept out of history. To leave the sensors out of history entirely, add this to `configuration.yaml`:

```yaml
recorder:
  exclude:
    entity_globs:
      - sensor.holiday_lighting_*_color
```

## Dashboard card

[`examples/dashboard-card.yaml`](examples/dashboard-card.yaml) is a ready-made card using only built-in cards: the Enabled switch, tonight's holiday and colors, when the lights turn off, the next holiday, a theme picker, and On / Next / Off buttons. In a dashboard, choose **Edit → Add card → Manual** and paste it in.

## Sidebar panel

**Holiday Lights** in the sidebar is the place to run the lights from. Everyone with access to Home Assistant can open it.

- **Top:** the **Enabled** switch and the **Theme** picker.
- **The bulbs** show each light in the color it's showing now (dark when off, striped when someone changed it by hand, dashed when left out). Tap a bulb to see its color, **leave it out tonight** (it goes back to how it was, and rejoins the show tomorrow), put it back, or **give it back to the show** after someone changed it by hand.
- **Buttons:** **Turn on now**, **Next colors**, **Turn off for tonight** and **Use default colors tonight**.
- **Tonight:** a timeline from sunset to the off time with a marker for now, and why the lights are waiting (for example the sun's height against your setting). Keep them on **30 minutes, 1 or 2 hours longer**, or pick an off time, for tonight only. After they've turned off, **On for 1 more hour** brings them back.
- **Theme music:** play it, stop it for tonight, and set the volume (when speakers are picked in the settings).
- **Coming up:** the next three weeks, night by night, and how many days until the next holiday.
- **Holidays:** every holiday with its colors, dates, effect and number of lights. **Preview** plays a holiday's effect on the page's bulbs without touching your lights.
- **Last nights:** when the lights came on and went off over the last two weeks, and which lights were changed by hand or didn't respond.

Admins also get:

- **Tonight's look:** brightness, speed and effect for tonight only. **Keep these** saves them to the holiday.
- **Try on the lights:** shows a holiday on your real lights for 2 minutes, then goes back to what was showing before (or turns them back off).
- **Add holiday**, **Edit**, **Remove** and **Settings**, using the same forms as Settings → Devices & services.

Changes made on the page for tonight (off time, look, left-out lights, stopped music) last until noon the next day and survive a restart.

## Repairs and diagnostics

- **Repairs** (Settings → System → Repairs) flag a holiday whose lights are unavailable when it runs. They clear on their own once fixed.
- **Diagnostics**: download from the integration's ⋮ menu to attach to a bug report.

## Icon

The integration ships its own icon in `custom_components/holiday_lighting/brand/`, with light and dark versions. Home Assistant shows it automatically.

## Troubleshooting

### The lights came on while it was still light

When the Enabled switch turns on, Holiday Lighting checks straight away whether it is dark enough, the same check it makes every minute. With **Dark detection** set to **either**, a low reading from the illuminance sensor alone is enough, even in daylight (a sensor indoors or in shade often reads low). Choose **Both** if the sensor should only matter once the sun is low, or **Sun elevation** if the sun alone should decide, and check the sensor's reading against **Illuminance threshold**. With **Use nightly schedule** off, the lights run whenever the Enabled switch is on.

### Diagnostics and debug logs

When something goes wrong, download diagnostics from **Settings → Devices & services → Holiday Lighting → ⋮ → Download diagnostics** and check the file before you share it.

For debug logs, use **Enable debug logging** on the integration page, or add this to `configuration.yaml` and restart:

```yaml
logger:
  logs:
    custom_components.holiday_lighting: debug
```

Then open an [issue](https://github.com/bisman-automations/ha-holiday-lighting/issues/new/choose) with the diagnostics, the log, and your Home Assistant and Holiday Lighting versions.

## Development

Tests run inside a real Home Assistant through
[pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component).
You need Python 3.14 for the current Home Assistant.

```bash
python3.14 -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
pip install "$(python -c 'import json, homeassistant.components.frontend as f, pathlib; print(json.loads((pathlib.Path(f.__file__).parent / "manifest.json").read_text())["requirements"][0])')"
ruff check . && ruff format --check .
pytest
```

The second `pip install` adds the Home Assistant frontend package that the
installed Home Assistant uses. Holiday Lighting depends on the frontend for its
sidebar page, so the tests can't set it up without it.

To test against the oldest supported Home Assistant (2026.8), use Python 3.14 and
`pip install -r requirements_test_min.txt` instead, then the same frontend line.

CI runs the same checks on every push and pull request, on both Home Assistant
versions, plus hassfest, HACS validation and the shared repo standards, using the
workflows in [bisman-automations/.github](https://github.com/bisman-automations/.github).
Releases are drafted from [CHANGELOG.md](CHANGELOG.md); see [CLAUDE.md](CLAUDE.md).

## License

MIT. See [LICENSE](LICENSE).
