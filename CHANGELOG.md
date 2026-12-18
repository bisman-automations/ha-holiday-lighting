# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.17.0] - 2026-12-18

### Added

- **Dark detection: Both.** A new choice under **Dark detection** turns the lights on only when the sun is low *and* the illuminance sensor reads dark. Use it when a sensor in the shade, or indoors, reads dark during the day and the lights came on as soon as you switched holiday lighting on. **Either** works as before: one of the two is enough.

### Fixed

- **Last nights lists daytime runs under the right day.** Lights turned on and off in the morning (to try them, or with **Turn on now**) were listed under the night before, and replaced that night's entry. They're now listed under the day they ran, and the night before stays in the list. Lights still on after midnight count for the evening they started, as before.

## [1.16.1] - 2026-12-11

### Fixed

- **Off tonight without the nightly schedule.** With **Use nightly schedule** off, an off time set for tonight on the sidebar page was ignored and not shown, and **Turn off for tonight** was undone a minute later because the lights came straight back on. Both now hold until the next night (noon), and the page shows the off time.

### Changed

- **Clearer wording when the schedule is off.** The sidebar page says the lights aren't on a nightly schedule instead of showing an empty off time, and the **Use nightly schedule** setting says that darkness and the off times aren't used while it's off.

## [1.16.0] - 2026-12-06

### Added

- **Saint Nicholas (December 6) is a built-in holiday.** Bishop's red, white and gold: his red and white vestments, and the gold he left for a poor family. Choose it under **Add holiday** (or when setting up). Like the other one-day feasts, it takes tonight over from Advent and Christmas.

## [1.15.0] - 2026-12-04

### Added

- **Type a color code.** Each color in a holiday, and each default color in the settings, now has a **Color code** box next to the picker. Type a hex code such as `#FFB46B` or red, green and blue numbers such as `255, 180, 107` to get exactly that color, for example a warm white that matches your strips. A code is used instead of the picker; a code that can't be read is pointed out before anything is saved.

### Changed

- **Dark detection explained.** The README now says that with dark detection set to **either**, a dark reading from the illuminance sensor alone starts the lights, and has a troubleshooting note for lights that come on while it's still light.

## [1.14.0] - 2026-11-29

### Added

- **Plugs and plain lights.** A Christmas tree on a smart plug, an inflatable or a porch lamp can now come on and go off with the holiday lights without being part of the colors. Pick them under **Also turn on** in a holiday, for every holiday night in the settings, or for nights with no holiday (this works with or without default colors). Switches are switched on, and lights are turned on as they are. They follow the same schedule, are left alone for the night if someone switches them by hand, and go back to how they were when you turn holiday lighting off. The sidebar page shows them under the bulbs, where you can leave one out for tonight.

## [1.13.4] - 2026-11-21

### Fixed

- **Game nights from the calendar.** If a calendar holiday's calendar couldn't be read on a new night, Holiday Lighting kept going by the night before and could show that holiday again. It now goes by the holiday dates until the calendar can be read.
- **After turning the lights off.** For a minute after the lights turn off, Holiday Lighting turns back off any bulb a slow, earlier color command lights up again. Ending that minute ran outside Home Assistant's main loop, which isn't safe; it now runs where it should.

### Changed

- **One less write on each start.** After Home Assistant starts or the integration reloads (it does whenever you save a holiday), the first check no longer saves the same state again.

## [1.13.3] - 2026-11-20

### Changed

- **Fewer writes during a show.** While the lights change colors, Holiday Lighting used to save its state every minute just to remember where the colors were, about 300 writes a night. That position is now saved at most every 15 minutes, and always when Home Assistant stops or the integration reloads. Everything else is still saved straight away.
- **A smaller history database.** The Status sensor's sun height changes every minute, so Home Assistant stored a new set of its details every minute. The sun height is now left out of history, as Home Assistant's own Sun integration does. The sensor still shows it.

## [1.13.2] - 2026-11-20

### Fixed

- **Development instructions.** The README's test steps now also install the Home Assistant frontend package. Holiday Lighting needs it for its sidebar page, so the tests couldn't start without it.

### Changed

- **Ruff 0.17.6.** Linting uses the current Ruff release.

## [1.13.1] - 2026-11-15

### Changed

- **Far fewer writes.** Holiday Lighting checks the lights every minute and used to save its state every time, about 1,440 writes a day. It now saves only when something changed.
- **Light sensors.** With a light sensor deciding when it's dark, a new reading now only re-checks the lights when it crosses your threshold, not on every reading.
- **The Holiday Lights page.** It no longer re-counts every entity in Home Assistant on each state change, and it stops asking for updates in a hidden browser tab or on a switched-off screen, catching up once when it's seen again.

## [1.13.0] - 2026-11-14

### Added

- **A bigger Holiday Lights page.** The sidebar page now runs the whole show:
  - The **Enabled** switch and **Theme** picker at the top.
  - **Tonight's timeline**: sunset, on and off times with a marker for now, and why the lights are still waiting (the sun's height or the light level against your setting).
  - **Keep them on longer tonight**: 30 minutes, 1 or 2 hours more, or pick tonight's off time. After they've turned off, **On for 1 more hour** brings them back.
  - **Tap a bulb** to see its color, leave that light out tonight, put it back, or give it back to the show after someone changed it by hand.
  - **Theme music** controls: play, stop for tonight, and volume.
  - **Coming up**: the next three weeks night by night, and the days until the next holiday.
  - **Holidays** with their colors, dates, effect and lights, and a **Preview** that plays the effect on the page without touching your lights.
  - **Last nights**: when the lights came on and went off, and which lights were changed by hand or didn't respond.
  - For admins: **tonight's brightness, speed and effect** (with **Keep these** to save them to the holiday), **Try on the lights** for 2 minutes, and **Add**, **Edit**, **Remove** and **Settings** right on the page.
  - A better layout on phones.

## [1.12.3] - 2026-11-14

### Changed

- **Renaming an entity keeps it running.** From Home Assistant 2026.11, when you change one of this integration's entity IDs, the entity moves to its new ID in place instead of being removed and added again, as Home Assistant now expects. Everything keeps working the same.

## [1.12.2] - 2026-11-13

### Changed

- **Smoother updates.** Each kind of entity now tells Home Assistant how many updates it can take at once, as Home Assistant recommends. Nothing changes in how anything looks or works.

## [1.12.1] - 2026-11-10

### Changed

- **Install from the Marketplace by searching for Holiday Lighting.** Home Assistant 2026.11 renames HACS to the Marketplace, so the install steps start by searching the Marketplace. Searching HACS stays for Home Assistant 2026.10 and older, and adding the repository as a custom repository remains the fallback.
- **Ruff 0.17.4.** Linting uses the current Ruff release.

## [1.12.0] - 2026-10-31

### Added

- **Theme music.** Holidays can play music on Music Assistant speakers while their lights are on. Pick the speakers, and optionally a volume, in **Configure**. The music starts when the lights turn on, repeats, changes with the holiday, and stops when the lights turn off. Each holiday plays a playlist found by its name, such as *Halloween music*, unless you choose a playlist or link in its new **Theme music** section, or turn music off for it. With no speakers picked, nothing changes.
- **Buttons on the Holiday Lights dashboard.** Turn on now, Next colors, Turn off for tonight and Use default colors tonight are now under the bulbs, so you don't have to look for the button entities. A button that can't be used right now is greyed out. If one doesn't work, the reason shows under the buttons.

## [1.11.2] - 2026-10-30

### Fixed

- **The Holiday Lighting device no longer shows "unknown" as its manufacturer and model.** It now shows Holiday Lighting and Holiday light schedule.

## [1.11.1] - 2026-10-30

### Changed

- **Install from the Marketplace.** The README now explains how to install from the Marketplace that replaces HACS in Home Assistant 2026.11, with its own button. The HACS steps stay for Home Assistant 2026.10 and older, and an install you already have moves over by itself.

## [1.11.0] - 2026-10-30

### Changed

- **Requires Home Assistant 2026.8 or newer.**
- Saving after you change a light by hand finishes before Holiday Lighting unloads, instead of running on afterwards.
- The README follows the same layout as the other bisman-automations integrations: a button that opens it in HACS, a button that starts setup, and troubleshooting steps for debug logs and diagnostics.
- Each release now includes `holiday_lighting.zip` for installing without HACS.
- The changelog no longer keeps an Unreleased section, and the agent notes follow the updated shared release rules.

### Fixed

- The tests failed on Home Assistant 2026.10, which changed how forms are sent to the browser. The forms themselves worked. The tests now check every setup, options, holiday and edit form the same way Home Assistant sends it, on the oldest supported release and the newest.

## [1.10.3] - 2026-10-23

### Changed

- The Holiday Lights panel names each bulb after its light (for example "Front Entrance Light") instead of the sensor name, and wraps long names.
- The status shows as a readable label, such as "Waiting For Dark" instead of `waiting_for_dark`.

## [1.10.2] - 2026-10-18

### Changed

- The HACS check now runs every validation, including the brand icon, so the integration can be listed in the HACS catalog.

## [1.10.1] - 2026-10-17

### Fixed

- The Holiday Lights panel said "No lights are set up" when lights were off. It now lists every light, including ones that are off.

## [1.10.0] - 2026-10-17

### Added

- **Holiday Lights** sidebar panel. It shows one bulb per light in the same color the light is showing now, glowing and fading as the lights change. Below the bulbs are the status, active holiday, and when the lights come on and go off. It's visible to all users.
- A loading state in the panel: shimmering placeholders until the integration's data arrives.

## [1.9.2] - 2026-10-17

### Added

- Activity (logbook) entries when a holiday turns lights on: "Holiday Lighting turned on for <holiday>" on each light. Previously Activity showed only "Light: Turn on light" with no link to this integration.

## [1.9.1] - 2026-10-16

### Changed

- Schedule calendar events are titled `Holiday Lights: <holiday>`, and the event covering tonight says `Holiday Lights for Tonight: <holiday>`. Before, they showed only the holiday name.

## [1.9.0] - 2026-10-16

### Added

- **Lights on at** sensor (`sensor.holiday_lighting_lights_on_at`). It shows when the lights come on tonight: the time they came on once they're on, or the predicted sunset-based time before that. After the lights are done for the night it shows tomorrow's predicted time. It's unknown when it can't be predicted (lux sensor only, or no holiday that night).

## [1.8.1] - 2026-10-16

### Fixed

- Home Assistant logged a deprecation warning for every sun calculation (`get_astral_location` is removed in HA Core 2027.7). Solar elevation is now calculated directly with astral. Results are unchanged.

## [1.8.0] - 2026-10-10

### Added

- **Use default colors tonight** button. It shows the default colors instead of tonight's holiday. If the lights are on, they switch right away; if not, tonight starts with the default colors. Active holiday, Lights off at, the color sensors, and the schedule calendar all show the default colors for tonight, then go back to the holiday the next day. Picking a theme cancels it. The button is unavailable if no default colors are set.
- The example dashboard card has a **Default** button.

## [1.7.4] - 2026-10-09

### Changed

- **Active holiday** never goes to Unknown. When the lights are off (before dark, after the off time, or with holiday lighting disabled), it shows the holiday picked for tonight, or `Default colors` on nights with no holiday. If there's no holiday and no default colors are set, it shows `No holiday`. A new `showing` attribute says whether the lights are on for it.
- The example dashboard card always shows the holiday and its colors, with the status and off time underneath.

## [1.7.3] - 2026-10-09

### Changed

- **Lights off at** always shows the next off time instead of going to Unknown. Before dark it shows tonight's off time. When the lights turn on it's recalculated from the on duration, whichever comes first. After the lights turn off, it moves to the next night's off time. It's only Unknown when holiday lighting is disabled, the schedule is turned off, or the holiday stays on all night.

## [1.7.2] - 2026-10-09

### Fixed

- The integration failed to load on Home Assistant 2026.10 ("cannot import name 'async_extract_referenced_entity_ids'"). Home Assistant moved that helper in 2026.10; Holiday Lighting now uses the new location, which also works on older versions.

## [1.7.1] - 2026-10-08

### Changed

- Changes made outside Home Assistant (for example, in a bulb's own app) are no longer detected as manual changes.

### Fixed

- **Turn off for tonight** left some lights on. With slow lights, late color reports from earlier steps looked like someone changing the lights by hand, so those lights were marked "Manual" and skipped. Manual changes are now detected from light commands sent by something other than this integration (the app, an automation, a remote, a voice assistant), not from reported colors.
- **Turn off for tonight** now turns off every holiday light, including ones changed by hand. The nightly schedule still leaves those alone.
- Lights could come back on after turning off, when a slow color command reached a bulb late. For a minute after turning off, a light turned back on by one of this integration's own late commands is turned off again.
- **Turn off for tonight** no longer waits behind a color step stuck on slow lights.

## [1.7.0] - 2026-10-07

### Added

- **Schedule calendar** (`calendar.holiday_lighting_schedule`). It shows what will light up each night in Home Assistant's Calendar, with overlaps already resolved and the colors, effect, off time, and number of lights in each event. Nights with no holiday show the default colors, if set.
- The example dashboard card includes a week view of the schedule.

## [1.6.0] - 2026-10-07

### Added

- **Default colors.** A new setting picks colors (for example, white) to show on the default lights on nights with no holiday, on the same schedule. Holidays take over on their dates. Leave it empty to keep the lights off when there's no holiday.
- **A color sensor for each light**, such as "Front Entrance Light color". It shows the color the light is displaying right now, `Off`, or `Manual` if someone changed it by hand, with hex, RGB, how it's shown (in color, as a white, or as a brightness), and the holiday as attributes. Sensors for lights no longer used are removed.
- Diagnostics show whether the integration is busy, how many light commands timed out, and how many rotation steps were skipped.

### Fixed

- Status showed **Disabled** while the lights were still confirming they had turned on. It now shows **On** as soon as the lights are told to turn on.
- A slow or unresponsive light could hold up the integration indefinitely, delaying everything behind it, including turning the lights off at the off time. Light commands now give up after 15 seconds and carry on.
- With a short rotation interval, color steps could pile up behind slow lights. A step is now skipped if the previous one is still running.

## [1.5.0] - 2026-10-07

### Added

- **Relative to Advent** date type: a number of days from the First Sunday of Advent, or the whole season through Christmas Eve. Calculated every year.
- **Liturgical presets:** Advent, Gaudete Sunday, Christ the King, Mardi Gras, Palm Sunday, Ascension (Sunday), and Trinity Sunday.
- **Lights without color now take part.** Color-temperature lights show a matching warm, neutral, or cool white, and dimmable white lights show a brightness for each color. The Active holiday sensor lists them under "Lights shown in white."
- **Buttons:** Turn on now, Next colors, and Turn off for tonight.
- **Dashboard card** in `examples/dashboard-card.yaml`.

### Changed

- When holidays overlap, the one that ends first wins, then the shorter one. Before, only length counted, so a long Advent (up to 28 days) could lose to the Christmas preset on December 1. Every other overlap resolves the same way, except that on December 26 Christmas now beats Kwanzaa.
- Changing a color-temperature light by hand is now recognized as a manual change.

### Removed

- The "lights can't show colors" repair, since those lights are now handled. Existing ones clear on their own.

## [1.4.1] - 2026-10-07

### Changed

- **Add holiday** only lists presets you haven't added yet. A holiday made from a preset stays linked to it even if you rename it; deleting it makes the preset available again.

## [1.4.0] - 2026-10-07

### Added

- **More presets:** Presidents' Day, Earth Day, Cinco de Mayo, Month of the Sacred Heart of Jesus, Father's Day (3rd Sunday of June), Juneteenth, Patriot Day, Día de los Muertos, and Kwanzaa.
- **Catholic feast day presets:** Epiphany, St. Joseph, Annunciation, Divine Mercy Sunday, Pentecost, Corpus Christi, Feast of the Sacred Heart, Immaculate Heart of Mary, Assumption of Mary, All Saints' Day, All Souls' Day, Immaculate Conception, and Our Lady of Guadalupe. Easter-relative feasts are calculated every year.
- **Days from Easter** for "Relative to Easter" holidays, so a custom holiday can be any day around Easter, like Ascension or Trinity Sunday. Existing Easter holidays are unchanged.
- **Open in HACS** and **Add integration** buttons in the README.

## [1.3.1] - 2026-10-07

### Fixed

- Adding or editing a holiday failed with "Not all required fields are filled in." A required switch inside the collapsed **Schedule for this holiday** section started out blank. The section now opens pre-filled and nothing in it is required.
- Editing a holiday now shows its saved schedule override. Before, the section showed empty, and saving cleared the override.

## [1.3.0] - 2026-10-06

### Added

- **Sun elevation source.** Dark detection can read the sun's elevation from the Sun integration (`sun.sun`) or any sensor reporting degrees, instead of calculating it. If the entity is unavailable, it falls back to the calculation.
- The Status sensor and diagnostics show the current sun elevation.

## [1.2.0] - 2026-10-06

### Added

- **New holiday date types.** A weekday rule (e.g. 4th Thursday of November), days around Easter (calculated every year), one-time events with a year, and calendar holidays that turn on any night a calendar has an event, optionally only events whose title contains a keyword.
- **More presets:** Mother's Day, Memorial Day, Labor Day, and Veterans Day.
- **Effects.** Whole-house cycle, whole-house fade, and twinkle, alongside chase and static.
- **Per-holiday schedule.** A holiday can stay on all night or use its own duration or hard off time.
- **Weekend hard off time** for Friday and Saturday nights.
- **Manual changes are respected.** A light changed by hand is left alone for the rest of the night (can be turned off in settings).
- **Repairs** for lights that can't show color or are unavailable.
- **Diagnostics** download.
- **Integration icon,** with light and dark versions (Home Assistant 2026.3+).

### Changed

- Easter and Thanksgiving presets now follow the real date each year instead of a fixed window.
- "Rotate" mode is now called **Chase**. Existing holidays keep working unchanged.

### Fixed

- If Home Assistant missed a night's off time (for example, restarting at 11:00 PM), the lights stayed off the following night. They now turn off as soon as Home Assistant is back and come on as usual the next evening.

## [1.1.0] - 2026-10-06

### Changed

- **Colors** are chosen with a color picker instead of typed. Add as many as you like, give each an optional name, and drag them into the order they rotate in.
- **Lights** can be dragged to reorder, in holidays and in the default lights.

Holidays saved by 1.0.0 keep working and open in the new editor with their colors in the same order.

## [1.0.0] - 2026-10-06

First release.

### Added

- **Holidays.** Add as many holidays as you like, each with a yearly date range (`MM-DD`, can wrap the new year), colors, an ordered list of lights, mode, rotation interval, brightness, and transition. Holidays appear on the integration page with native add, edit, and delete.
- **Presets.** New Year's, Valentine's Day, St. Patrick's Day, Easter, Independence Day, Halloween, Thanksgiving, and Christmas. Pick any during setup or when adding a holiday.
- **Colors.** Enter hex codes or color names, e.g. `red, green, #FFFFFF`.
- **Color rotation.** Each color moves one light down the list every interval, or choose static colors.
- **Overlapping holidays.** When date ranges overlap, the shorter range wins.
- **Nightly schedule.**
  - Lights turn on when it is dark, based on sun elevation, an illuminance sensor, or either.
  - They stay on for a set duration and turn off at a hard off time, whichever comes first. Off times before noon count as after midnight.
  - Once off, lights stay off until the next evening.
  - Darkness only starts the lights; a lux sensor brightening afterward won't turn them off early.
- **Always-on mode.** With the schedule turned off, lights run whenever holiday lighting is enabled.
- **Entities.**
  - `switch.holiday_lighting_enabled` arms holiday lighting.
  - `select.holiday_lighting_theme` chooses Auto or a specific holiday.
  - `sensor.holiday_lighting_status`, `sensor.holiday_lighting_active_holiday`, and `sensor.holiday_lighting_lights_off_at` report what is happening.
- **Services.** `holiday_lighting.start` (optional `holiday`), `holiday_lighting.stop`, and `holiday_lighting.advance`.
- **Restore.** Turning holiday lighting off puts each light back to its previous on/off state, brightness, and color.
- **Resume after restart.** State is saved, so a restart picks up with the same off time.
- **HACS support,** with CI for hassfest, HACS validation, and tests.

**Known limitations:**

- Easter and Thanksgiving presets use a fixed date window; adjust the dates each year.
- One schedule applies to all holidays.
- Requires Home Assistant 2026.2 or newer.

[1.17.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.16.1...v1.17.0
[1.16.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.16.0...v1.16.1
[1.16.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.15.0...v1.16.0
[1.15.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.14.0...v1.15.0
[1.14.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.13.4...v1.14.0
[1.13.4]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.13.3...v1.13.4
[1.13.3]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.13.2...v1.13.3
[1.13.2]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.13.1...v1.13.2
[1.13.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.13.0...v1.13.1
[1.13.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.12.3...v1.13.0
[1.12.3]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.12.2...v1.12.3
[1.12.2]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.12.1...v1.12.2
[1.12.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.12.0...v1.12.1
[1.12.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.11.2...v1.12.0
[1.11.2]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.11.1...v1.11.2
[1.11.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.11.0...v1.11.1
[1.11.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.10.3...v1.11.0
[1.10.3]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.10.2...v1.10.3
[1.10.2]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.10.1...v1.10.2
[1.10.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.10.0...v1.10.1
[1.10.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.9.2...v1.10.0
[1.9.2]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.9.1...v1.9.2
[1.9.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.9.0...v1.9.1
[1.9.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.8.1...v1.9.0
[1.8.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.8.0...v1.8.1
[1.8.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.7.4...v1.8.0
[1.7.4]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.7.3...v1.7.4
[1.7.3]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.7.2...v1.7.3
[1.7.2]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.7.1...v1.7.2
[1.7.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.7.0...v1.7.1
[1.7.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.6.0...v1.7.0
[1.6.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.5.0...v1.6.0
[1.5.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.4.1...v1.5.0
[1.4.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.3.1...v1.4.0
[1.3.1]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/bisman-automations/ha-holiday-lighting/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/bisman-automations/ha-holiday-lighting/releases/tag/v1.0.0
