# Demo master (ESP32-C3 + game buzzer)

Owner: **@spicybutter (PM)** · firmware **v1.8.0** · see
[the demo mode plan](../README.md). For the AI team: [what changed and what the agent needs](AI-TEAM-NOTES.md) and [how to write the demo prompt](AI-PROMPT-GUIDE.md).

The **demo master** sits on the ECE SPARK booth table between the Raspberry Pi 5 and the monitor.
It holds the demo home's **scenario library** and **randomizer**, reads the **game buzzer**,
publishes the demo data over MQTT and serves the **web interface** shown on the booth monitor.

## Hardware

| Part | Notes |
|---|---|
| **LuatOS ESP32-C3 Core** | Same board family as the emulator ESP32; Wi-Fi on the booth network. The dev board is the native-USB variant (USB-Serial/JTAG) |
| **Game buzzer** | An Amazon game buzzer on **2 × AA batteries**; a press makes its LED blink and plays a sound. Two wires go to the ESP32-C3: signal and GND (see below) |

**Pins used:**

| GPIO | Use |
|---|---|
| **3** | Buzzer input. Pressed = **high**, internal pull-down. **Bench test:** short **3V3 to IO03** |
| 12 | Onboard LED D4: blinks while the house is rolling (`CONFIG_DM_LED_GPIO`, -1 = off) |

## What it does

| Feature | Behaviour |
|---|---|
| **Demo home** | [`demo/demo_home.json`](demo/demo_home.json): **10 areas, 182 values** (v1.4.0). The 9 areas of the AI team's [demo device inventory](../../ai/docs/demo-device-inventory.md) (home, master and second bedroom, kitchen, living room, bathroom, garage, office, laundry) plus **Outside** (the weather and the yard). Device and household states (lights, fans, AC, blinds, oven, stove, fireplace, space heater, garage door, car, doors, security alarm, water main, power…) and in every room the full sensor set plus **smoke, carbon monoxide and noise**; water-leak sensors in the kitchen, bathroom, garage and laundry. See [New in v1.4.0](#new-data-in-v140) |
| **Scenario library** | **75** built-in scenarios in 9 groups, made for the booth: 5 normal and 70 dramatic, most of them across several rooms (see [Scenario library](#scenario-library)). Up to **200**, 32 values each; add, edit and delete them on the admin page. Edits are saved in flash (`demolib` partition) |
| **Scenario loop** | Picks a random scenario (never the same twice), publishes it, waits the interval (default **30 s**, counted from the last change, buzzer rolls included), picks the next. The source can also be random rolls, or a mix |
| **Buzzer press** | Every value rolls for **1 s** on the demo page, then lands on a **random roll** (since v1.8.0): a normal home with about **30 %** of its values pushed well outside normal, anywhere out to their caps, so there's always plenty for the agent to act on (see [Buzzer rolls](#buzzer-rolls)). Incident rolls are still a choice on the admin page. The loop's next step comes one interval after it lands |
| **Buzzer lock** | After **every** change, a buzzer roll or a loop step alike, the buzzer is locked for **15 s** (set on the admin page) so the AI has time to react: presses are ignored (v1.3.0; before, only buzzer rolls locked it, for 30 s) |
| **Checking the AI** | Every scenario has an **expected AI response** ("Turn on the kitchen purifier and fan…"), editable on the admin page. The admin page's **Now playing** card shows it next to a checklist worked out from the current values (also for random rolls) and to **what the AI actually said**: the demo master listens, read-only, to `intellithings/ai/summary`, the per-room `intellithings/ai/rooms/<room>/summary`, `…/inference_status` and each node's `…/display`, and times each message against the scenario's start (see [What it reads](#what-it-reads-from-the-ai)). The expectations are never published, so the agent can't see them |
| **Three ways to press** | The game buzzer (GPIO3), the **red button** on the demo page, and the **Space** key on the demo page |
| **Buzzer handling** | A quick tap counts: the press is caught on the edge and confirmed after **2 ms** of contact in total (or a burst of pulses, when the buzzer's signal follows its LED or sound). **One press per touch:** someone holding the buzzer rolls once; it re-arms after **200 ms** of quiet. While it's held, the red button on the demo page shows as pressed. A press during the lock makes the page shake and say how long until it unlocks, the same as a web press |
| **Random limits** | Every number has caps (never crossed) and a normal range; every bool a chance of true. Editable on the admin page, saved in flash. Published in °C |
| **MQTT** | One retained topic per area under `intellithings/demo/` (the prefix is a setting), plus the doorbell event. **Never calls the LLM**: HA automations decide when the agent runs |

## The web interface

Open `http://<board IP>/` (the IP is in the serial log and on the admin page). The board's
hostname is `intellithings-demo`.

- **`/` — demo page**, for the booth monitor (public; redesigned in v1.7.0, made for 1920×1080;
  v1.7.1 follows the 3D dashboard's design language: near-black #0c0c0c, #141414 cards, #292929
  borders, flat 6 px corners, an 8 px grid, Space Grotesk (built into the firmware since v1.7.2, served at
  `/fonts/space-grotesk.woff2`, SIL Open Font License), blue #60a5fa for
  the AI, amber #e8b86d for warnings, gentle fades instead of glows):
  - **top bar:** the IntelliThings logo with "Demo", the scenario's group and title, the
    countdown to the next one, and a **clock showing the scenario's time** (not the real time);
  - **left, top: what the AI said** (`intellithings/ai/summary`) in large text, with how long
    ago. "Thinking…" while the agent runs; an answer written before the current scenario is
    dimmed and marked "from the last scenario";
  - **left, bottom: the AI's messages for the master bedroom, kitchen and living room** (the
    per-room summary, or a node's display copy), colored like that room on the map; they say
    "Thinking…" too while the agent runs. Since v1.7.3 the living room isn't a sensor node room
    any more (only the master bedroom and kitchen carry the NODE tag);
  - **right: the house map:** one block per room, laid out like the house (bedrooms and
    bathroom on top; living room, kitchen and office; garage, laundry and outside), each with its
    temperature and up to two short lines for what's wrong (smoke, CO, leak, someone inside,
    fumes…). Amber = outside normal, red and pulsing = dangerous. Household alerts (alarm
    triggered, power out, door unlocked…) show as pills above the map; the outside block shows
    the weather and any weather alert;
  - a "Someone rang the doorbell" notice when the doorbell rings;
  - **the game buzzer's status** (v1.7.4), in the top bar for whoever stands at the buzzer:
    "Press the buzzer" with a red light when it's ready, "Rolling…" during the roll, "Wait 0:09"
    with a grey ring while it's locked (15 s after every change), and "Locked · 0:07" in amber
    with a shake when someone presses too early. The light dims while the physical buzzer is
    held down;
  - a small ⚙ in the bottom-right corner opens the admin page (or go to `/admin`);
  - the red **Roll the house** button in a third column, **only if "On-screen buzzer button" is
    on** in the admin settings (off by default: the game buzzer on the table is the real one).
    **Space** rolls the house either way;
  - the full readings aren't on this page any more: the admin page has them.
- **`/admin` — admin page**, behind a PIN (**default `1234`**). It's a speed bump for visitors,
  not security: the page and its API are on the open LAN.
  - **Now playing** (top of the overview): the running scenario, its expected AI response, a
    checklist from the current values (urgent / act / calm), the AI's thinking status, overall
    summary and one summary per room in the demo's room order (rooms with none yet are listed),
    each timed from the scenario's start (amber = written before it). The copies the AI sends to
    the sensor nodes' displays are folded under **Sensor node display copies**.
  - **Overview:** demo state, buzzer presses (total, kept across reboots, and by source since
    boot), doorbell rings, MQTT status and topics, device (uptime, memory, Wi-Fi), recent events.
  - **Demo control:** publishing on/off, loop on/off, interval and source; roll length, buzzer lock,
    roll style (incidents, or chaos: any value within the caps) and the chance of a second
    incident; Roll now, Next step, Ring doorbell.
  - **Scenarios:** search, filter by group, play, edit (the expected AI response, "ring the
    doorbell", the values), delete, add; reset to the built-in library.
  - **Random limits:** caps and normal ranges per entity; reset all.
  - **Settings:** light/dark theme and animations for the demo page, °F/°C, the MQTT broker and
    topic prefix, the admin PIN, reboot.

Every setting is saved in NVS and survives a reboot; the loop and publishing settings are the
state the board boots into.

## MQTT

Follows the AI team's [demo device inventory](../../ai/docs/demo-device-inventory.md) (Nov 8):
**one topic per area**, under the prefix (default `intellithings/demo`). Still a **proposal**:
the proposed demo section of [`docs/interfaces/mqtt.md`](../../docs/interfaces/mqtt.md) predates
the inventory and needs syncing, with the Software and AI leads' review.

| Topic | QoS / retained | Payload |
|---|---|---|
| `<prefix>/status` | 1 / yes | `online` / `offline` (Last Will). Not in the inventory; kept so HA can tell the demo master is down |
| `<prefix>/home` | 1 / yes | Household states: `light_on`, `fan_on`, `front_door_locked`, `anyone_home`, `front_door_light_on`, `doorbell_motion`, and since v1.4.0 `back_door_locked`, `security_alarm`, `water_main_open`, `power_outage`, `occupants`, `power_usage_w`; `ts` |
| `<prefix>/clock` | 1 / yes | **New in v1.5.0:** the scenario's time, for HA, the agent and the nodes' displays. See [Scenario time](#scenario-time) |
| `<prefix>/outside` | 1 / yes | **New in v1.4.0:** the weather and the yard (fields [below](#new-data-in-v140)); `ts` |
| `<prefix>/<room>` | 1 / yes | Device states, then sensor readings, then `ts`. Rooms: `master_bedroom`, `second_bedroom`, `kitchen`, `living_room`, `bathroom`, `garage`, `office`, `laundry` |
| `<prefix>/home/doorbell` | 1 / **no** | `{"event":"doorbell_pressed","event_id":"boot-7-press-12","ts":"…"}`, once per ring |
| `<prefix>/home/updated` | 1 / **no** | New values are out: the agent's trigger (since v1.2.0). See [Triggering the agent](#triggering-the-agent) |

Example, `intellithings/demo/kitchen`:

```json
{"light_on":true,"fan_on":false,"blinds_position_pct":80,"purifier_on":false,"window_open":false,
 "oven_on":false,"stove_on":false,"microwave_on":false,"fridge_door_open":false,"water_leak":false,
 "temperature_c":22.4,"humidity_pct":41.2,"voc_index":112,"co2_ppm":684,"lux":312.5,
 "distance_mm":1180,"pm1_0_ugm3":3,"pm2_5_ugm3":5,"pm10_ugm3":7,"co_ppm":2,"noise_db":44,
 "smoke_detected":false,"presence":true,"ts":"2026-12-10T12:00:00-05:00"}
```

- **When:** every area is published whenever the values change (a scenario step, or a roll
  landing), and again after a reconnect. Nothing is published during a roll.
- **`ts`** is left out until the clock has synced, as in the node contract.
- **`<prefix>/home/updated`** follows every such publish, but not a reconnect (see below).
- **Time:** every scenario has a clock time (`home.time`, "03:00" in the JSON), and the time of
  day (`morning` / `afternoon` / `evening` / `night`) follows it. Both drive the fill rules
  (who's asleep, lights, blinds) and are published on `<prefix>/clock`, not in the `home`
  payload (see [Scenario time](#scenario-time)).
- **Doorbell:** rung when a scenario marked "doorbell" starts (built in: *Stranger at the door, nobody home*,
  *Doorbell at night*), or with **Ring doorbell** on the admin page. `event_id` stays unique
  across reboots (boot count + press count).
- **Not published any more:** the emulator-style `state` and whole-house `home` payloads and the
  per-node `<node_id>/sensors` copies. The emulator's own demo stand-in still uses them.
- **Still open:** Home Assistant needs entities for the v1.4.0 fields before the agent can see
  them (see [New data in v1.4.0](#new-data-in-v140)).
- **Still open (inventory, "Integration still to settle"):** command topics and applying the
  AI's actions to the simulated home, target limits (AC, humidifier), timing, and how the room
  topics map to the bedroom / kitchen / living-room displays.

### Triggering the agent

*Added in v1.2.0 (Dec 6); proposed, needs the AI lead's agreement.* So the agent doesn't wait
up to 5 minutes for its timer, the demo master publishes **`<prefix>/home/updated`** (QoS 1,
**not retained**) once for every new set of values, **right after** that set's area snapshots:

```json
{"event":"home_updated","event_id":"boot-7-update-12","source":"buzzer","kind":"roll",
 "name":"Random roll #4","ts":"2026-12-06T15:04:05-05:00"}
```

| Field | Meaning |
|---|---|
| `event_id` | Unique across reboots (boot count + update count); deduplicate on it |
| `source` | What caused it: `buzzer`, `web` (the demo page), `key` (keyboard on the demo page), `admin` (admin **Roll**), `loop` (the scenario loop), `play` / `next` (admin page), `boot` (the first scenario after a boot) |
| `kind` | `roll` (random values) or `scenario` (a library scenario) |
| `name` | The scenario's name, or the roll's ("Fire: Kitchen, Living room + Severe storm") |
| `ts` | Left out until the clock has synced |

- **Sent when the values land,** not when the buzzer is pressed: during the 1 s roll nothing
  new has been published yet.
- **Not sent** when the same values are only republished (reconnect, admin **Republish**), or
  while publishing is off.
- **For the agent:** run a cycle on each event. HA may need a moment to take in the retained
  snapshots, so wait about 1–2 s first. While the loop runs, events come every loop interval
  (30 s); filter on `source` if only visitor presses should trigger.
- **Spacing (v1.3.4):** the 15 s buzzer lock after every change plus the 1 s roll means two
  events are always **at least ~16 s apart**, so a cycle has that long before the next one.

### What it reads from the AI

Read-only, for the admin page's **Now playing** card. The demo master never publishes to these.

| Topic | What it is |
|---|---|
| `intellithings/ai/summary` | The overall summary (at most 255 characters) |
| `intellithings/ai/rooms/+/summary` | One summary per Home Assistant area (at most 60 characters), so the demo's rooms too. Added by the AI pipeline in PR #25 (Nov 15) |
| `intellithings/ai/inference_status` | `start thinking` / `stop thinking` |
| `intellithings/+/display` | The copies the pipeline sends to the nodes in `ai/config/display_nodes.json` (today the emulator's `emu-kitchen`, `emu-bedroom`, `emu-living-room`), folded away on the admin page |

> **Fixed in v1.1.0 (Nov 29):** v1.0.0 read only the node display copies, which cover just the
> three sensor node rooms, so the admin page never showed what the AI said about the demo's
> rooms (master bedroom, garage, office and so on) and its room text looked stuck. v1.1.0 reads
> the per-room topics. Not yet checked against the live pipeline (the team Wi-Fi wasn't
> available when it was flashed).

**If the AI's text still doesn't change:** all these topics are retained, and a failed AI cycle
publishes nothing (the pipeline only sends "start thinking" / "stop thinking"), so the page
keeps showing the last good text with its old time. The pipeline fails the whole cycle when the
model misses a room or writes more than 60 characters for one. Check `inference_status.json` in
the pipeline's output folder on the Pi (`~/.local/state/intellithings/mcp/`) or its systemd
journal; that's the AI team's side.

## Build and flash

**C on ESP-IDF v6.1**, like the emulator.

1. Copy `sdkconfig.local.example` to **`sdkconfig.local`** (gitignored) and fill in the Wi-Fi
   and broker login. **Never commit it.**
2. Build and flash (ESP-IDF v6.1 environment):

   ```bash
   idf.py build
   idf.py -p COM4 flash monitor
   ```

   After changing `sdkconfig.local` or `sdkconfig.defaults`, delete `sdkconfig` so the new
   defaults are picked up. The first flash (or a partition table change) needs `flash`, not
   `app-flash`.

**Version:** `PROJECT_VER` in `CMakeLists.txt` is the only place it's set.

### Editing the pages without reflashing

```bash
python tools/page_dev_server.py                      # built-in mock of the board's API
python tools/page_dev_server.py --board 192.168.1.5  # forward /api/* to a real board
```

Then open `http://localhost:8766/` and `/admin` (PIN `1234` on the mock). The pages are read from
`main/web/` on every request.

## HTTP API

| Endpoint | |
|---|---|
| `GET /api/state[?since=seq]` | State for the pages; `v` (values in entity order) only when they changed after `seq` |
| `GET /api/meta` | Areas, entities (limits, options), groups, scenario list |
| `GET /api/ai` | What the AI said (summary, thinking status, room summaries, node display copies) and `changed_ago_s`, for the demo page |
| `POST /api/press` | A press from the page: `{"src":"web"}` or `{"src":"key"}` |
| `POST /api/admin/login` | Checks the PIN |
| `GET /api/admin/status[?after=id]` | Overview data and events after `id` |
| `POST /api/admin/cmd` | `{"op":"publish","on":true}`, `loop` (`on`, `interval_s`, `source`, `mix_pct`), `settings` (`roll_s`, `hold_s`, `spread`, `abnormal_pct`), `roll`, `play` (`id`), `next`, `doorbell`, `republish`, `reset_counts` |
| `GET /api/admin/scenario?id=n` | One scenario with its values |
| `POST /api/admin/scenario` | `{"id":n or null,"name":"…","group":"air","expect":"…","doorbell":false,"set":{"kitchen.pm2_5_ugm3":160,…}}` |
| `POST /api/admin/scenario/delete` | `{"id":n}` |
| `POST /api/admin/library/reset` | Built-in library and limits |
| `POST /api/admin/limit` | `{"key":"kitchen.temperature_c","min":15,"max":38,"nmin":20,"nmax":25}` |
| `POST /api/admin/limits/reset` | Built-in limits |
| `POST /api/admin/settings` | Any of `host`, `port`, `username`, `password`, `keepalive_s`, `prefix`, `theme`, `animation`, `fahrenheit`, `pin` |
| `POST /api/admin/settings/reset`, `/api/admin/reboot` | |

Admin endpoints need the header `X-Admin-Pin`.

## Game buzzer wiring

The buzzer is a self-contained, battery-powered toy, so the plan is to **find a point on its PCB
that carries a voltage when it's pressed** and wire it to the ESP32-C3: **signal → GPIO3,
buzzer GND → ESP32 GND**. Things to check when testing the board:

- **Measure the voltage first** with a multimeter. 2 × AA is about **3.0–3.2 V** with fresh
  cells, just inside the ESP32-C3's 3.3 V logic. **Never feed it more than 3.3 V.** If the point
  you pick is higher, use a resistor divider.
- **Connect the grounds** (buzzer GND to ESP32 GND), or the signal has no reference.
- **Put a ~1 kΩ resistor in series** with the signal wire, to protect both boards if something
  is wired wrong.
- **Don't connect the buzzer's battery + to the ESP32's 3.3 V,** so the two supplies never fight.
- **The press may look like several pulses** if the tapped point follows the blinking LED or the
  sound, and **a quick tap may be only a few milliseconds long** (a multimeter averages, so it
  can show well under 3 V for a signal that peaks at 3 V). The firmware catches the edge with an
  interrupt, counts the press after 2 ms of contact in total within 20 ms (or 2 more pulses),
  and re-arms only after 200 ms of quiet, so a long hold counts once. Presses during the roll and
  the lock are ignored. Tune with `CONFIG_DM_BUTTON_MIN_PRESS_MS` (raise it if noise on the wire
  starts rolls) and `CONFIG_DM_BUTTON_RELEASE_MS`. The admin page shows the input (held, for how
  long) and how many edges were too short to count.
- **The ESP32-C3 reads high above about 2.5 V** (0.75 × 3.3 V). The buzzer's ~3 V is enough with
  fresh cells; if presses go missing as the batteries run down, measure the peak (not the
  average) and consider a transistor or comparator stage.
- **The best point is usually the switch contact itself** (a clean high/low), rather than the
  LED or speaker drive, which pulse.
- If the point that works is **low when pressed**, turn off `CONFIG_DM_BUTTON_ACTIVE_HIGH`
  (internal pull-up instead).

Avoid the C3's strapping pins (GPIO2, 8, 9), the onboard LEDs (GPIO12/13) and, on the native-USB
board variant, the USB pins (GPIO18/19).

## New data in v1.4.0

Added for the booth (Dec 10), **not yet in the AI team's inventory**; the agent sees them once
Home Assistant has entities for them.

| Where | Fields |
|---|---|
| `<prefix>/outside` (new) | `weather_condition` (clear, cloudy, rain, thunderstorm, snow, hail, fog, windy), `weather_alert` (none, heat_advisory, winter_storm, severe_thunderstorm, tornado_warning, flood_warning, high_wind, air_quality_alert), `temperature_c`, `humidity_pct`, `wind_speed_kmh`, `wind_gust_kmh`, `rain_rate_mmh`, `pressure_hpa`, `uv_index`, `aqi`, `pm2_5_ugm3`, `yard_motion`, `gate_open`, `sprinkler_on`, `patio_light_on` |
| Every room | `co_ppm` (carbon monoxide), `noise_db`, `smoke_detected` |
| Kitchen, bathroom, garage, laundry | `water_leak` |
| Devices | kitchen `stove_on`, `fridge_door_open`; living room `fireplace_on`; master bedroom `space_heater_on`; office and bathroom `window_open` |
| `<prefix>/home` | `back_door_locked`, `security_alarm` (disarmed, armed_home, armed_away, triggered), `water_main_open`, `power_outage`, `occupants`, `power_usage_w` |

- **Wider caps:** indoor temperature −20 to 95 °C (fires; garage −35 to 95), CO₂ up to
  5000 ppm, PM2.5 up to 500 µg/m³. The normal ranges didn't change, so only scenarios and
  rolls reach the extremes. The old "values never leave 60–100 °F" rule is dropped.
- **Fill rules for the new values:** the people count follows the occupied rooms, the alarm
  follows who's home and the time of day, rain and UV follow the weather and time of day, power
  use adds up every device that's on, and a power outage turns every powered device off.

## Scenario time

*Added in v1.5.0 (Dec 10); proposed.* Every scenario has a clock time (`home.time`, minutes
after midnight; written `"03:00"` in `demo_home.json` and set with a time picker on the admin
page), and the time of day follows it: night 21:00–04:59, morning 05:00–11:59, afternoon
12:00–16:59, evening 17:00–20:59. A buzzer roll picks a time in 5-minute steps inside its time
of day. The demo page's clock shows it.

`<prefix>/clock` (QoS 1, **retained**) carries it, published with the area snapshots on every
change, before `home/updated`:

```json
{"time":"03:00","time_of_day":"night","unix_time":1796889600,"utc_offset":-300,"ts":"2026-12-10T20:32:59-05:00"}
```

| Field | Meaning |
|---|---|
| `time` | The scenario's time, `HH:MM`, 24-hour |
| `time_of_day` | `morning`, `afternoon`, `evening` or `night` |
| `unix_time` | Today's date at the scenario's time, seconds since 1970 UTC. **`0` until the demo master's clock has synced** |
| `utc_offset` | Minutes from UTC at that time (`-300` = EST, `-240` = EDT) |
| `ts` | When it was published (the real time); left out until the clock has synced |

**For the sensor nodes:** `unix_time` and `utc_offset` are exactly the DWIN clock VPs
(`unix_time` → `0x1020–0x1021`, `utc_offset` → `0x1022`, see
[`display-vp-map.md`](../../docs/interfaces/display-vp-map.md)), so a node in demo mode writes them
as they are instead of its SNTP time, and goes back to SNTP when demo mode is off or
`<prefix>/status` is `offline`. That's node firmware work (Software).

## Scenario library

75 built-in scenarios (v1.4.0), each with its expected AI response, written around what the
agent can do today (room messages, the summary, at most one allowlisted action):

| Group | Count | Examples |
|---|---|---|
| Normal | 5 | Quiet weekday morning, everyone asleep, movie night |
| Fire | 12 | Kitchen fire spreading to the living room, garage fire with the car inside, smoke through the house at 3 am |
| Storm & weather | 12 | Tornado warning with the family asleep, blizzard and a power outage, heat advisory with the AC off |
| Water | 6 | Burst pipe in the laundry, flash flood in the garage, bathtub overflowing |
| Heat & cold | 8 | AC failure across the house, freezing bedrooms with windows open |
| Air quality | 8 | CO from the fireplace, party CO₂, paint fumes spreading |
| Security | 10 | Break-in at night with the alarm triggered, window smashed while away |
| Hazard | 8 | Car running in a closed garage, generator in the garage during an outage |
| Energy waste | 6 | Everything left on while away, heater and AC fighting |

The loop only plays library scenarios (source **Scenarios**, the default).

## Buzzer rolls

**Random rolls (the default since v1.8.0).** The buzzer starts from a normal, consistent home
(time, who's home, who's in which room), then each other value goes outside its normal range
with the admin page's **intensity** (default **30 %**):

- **numbers** land between the normal edge and the cap (the high side 70 % of the time: heat,
  CO, CO₂, smoke particles…), often near the edge but up to the extreme;
- **alarms** turn on (smoke, water leak, power outage, fridge door, gate, yard motion), and
  **devices** switch on or off at random;
- **options** take a value that isn't normal (alarm triggered, a weather alert, a stormy sky);
- the rest follows: rain and UV follow the weather, a wild rain rate brings a rainy sky, an
  outage turns every powered device off, and derived values and power use are worked out again.

With 1000 simulated rolls at 30 %: every roll has severe readings, about 12 of them across 7
areas, and about 28 values outside normal. The roll is named "Random roll" on the demo page;
the admin page's checklist lists what the agent should act on.

**Incident rolls** (choose *Incidents* on the admin page) build a home from the **incidents** in `demo_home.json` (17: fire, stove fire,
severe storm, tornado, blizzard, power outage, heat wave, deep freeze, flooding, burst pipe,
wildfire smoke, carbon monoxide, CO₂ build-up, break-in, intruder, prowler, devices left on):

1. **One incident**, plus a second with the admin page's chance (default **35 %**) and a third
   with half that. Incidents that contradict each other (someone home vs. nobody home) aren't
   combined.
2. Each starts in one of its rooms and spreads to a few others (`first` values where it starts,
   milder `next` values where it spreads), and sets its whole-house values (weather, alarm…).
3. The rest of the house follows the fill rules, so the home around the incident stays normal.
4. The roll's name says what happened ("Fire: Kitchen, Living room + Severe storm"); the demo
   page shows it and its group, and `home/updated` carries it.

`python tests/roll_check.py 1000` simulates rolls with a Python model of the rules
(`tools/demo_model.py`) and checks every roll and scenario for contradictions. With 1000 rolls:
99.6 % have at least one severe reading (about 4 per roll, over 2.4 rooms), against 2 per roll
for the old roll. The old roll's 15 % of values anywhere within the old caps mostly landed
somewhere mild and in unrelated rooms.

## Contracts

The demo topics and room payloads follow the AI team's
[demo device inventory](../../ai/docs/demo-device-inventory.md). They're still a proposal: the
demo section of [`docs/interfaces/mqtt.md`](../../docs/interfaces/mqtt.md) needs syncing with the
inventory, and the caps and normal ranges here are a draft.

## Layout

```
demo/demo-master/
├── CMakeLists.txt          project; PROJECT_VER
├── partitions.csv          4 MB: nvs, factory app (2 MB), demolib (128 KB since v1.4.0)
├── sdkconfig.defaults      tracked defaults (no secrets)
├── sdkconfig.local.example template for the gitignored sdkconfig.local
├── demo/demo_home.json     areas, entities, caps and the built-in scenarios (per the inventory)
├── tools/
│   ├── gen_demo.py         demo_home.json -> C tables at build time (validates them)
│   ├── demo_model.py       Python model of the fill rules and rolls (dev server, tests)
│   ├── gzip_asset.py       gzips the pages at build time
│   └── page_dev_server.py  serves the pages with a mock API, or forwards to a board
├── tests/
│   ├── roll_check.py       simulates rolls, checks the library for contradictions
│   └── mqtt_check.py
└── main/
    ├── main.c              start-up
    ├── demo_home.c         fill, roll and derive rules; runtime limits
    ├── library.c           the scenario library and limits in flash
    ├── engine.c            loop, roll, buzzer lock, doorbell, publishing per area
    ├── mqtt_link.c         the MQTT connection (Last Will on <prefix>/status)
    ├── ai_watch.c          read-only view of the AI's summary, thinking status and room messages
    ├── button.c            buzzer input and LED
    ├── settings.c          NVS settings and the press counter
    ├── web_server.c        pages and the JSON API
    ├── event_log.c         recent events for the admin page
    ├── wifi_manager.c, time_sync.c, json_writer.c   from the emulator
    ├── web/demo.html, web/admin.html
    └── web/fonts/          Space Grotesk (latin, 400-700) and its SIL Open Font License
```
