# Demo master: notes for the AI team

*For @ProgrammingJohn and the AI team · demo master **v1.5.0** (Dec 10) · from @spicybutter*

What changed in the demo master since v1.1.0, and what the agent and Home Assistant need to
know. Everything here is **proposed**: it's built and running on the demo master, but none of it
is in [`ai/docs/demo-device-inventory.md`](../../ai/docs/demo-device-inventory.md) or agreed in
[`docs/interfaces/mqtt.md`](../../docs/interfaces/mqtt.md) yet. Tell me what to rename or drop.

## What you need to do

1. **Create HA entities for the new fields and the new `outside` and `clock` topics** (tables below). Until
   then the agent can't see the weather, smoke, carbon monoxide, leaks or the alarm, and most of
   the new scenarios look calm to it. *Option:* I can make the demo master publish HA MQTT
   discovery configs so every demo entity appears in HA by itself. Say if you want that.
2. **Trigger the agent on `intellithings/demo/home/updated`** instead of waiting for the
   5-minute timer ([below](#the-agent-trigger)).
3. **Keep a cycle under about 16 s**: that's the shortest time between two new sets of values.
4. **Add the new fields to the demo device inventory** if you agree with them, or tell me what
   to change.

## Topics

All under the prefix `intellithings/demo` (QoS 1). Units are metric, as in every MQTT topic:
°C, km/h, mm/h. The demo page converts them to °F, mph and in/h for visitors.

| Topic | Retained | What | Since |
|---|---|---|---|
| `intellithings/demo/status` | yes | `online` / `offline` (Last Will) | v1.0.0 |
| `intellithings/demo/home` | yes | Household states | v1.0.0; 6 new fields in v1.4.0 |
| `intellithings/demo/outside` | yes | **New:** the weather and the yard | v1.4.0 |
| `intellithings/demo/clock` | yes | **New:** the scenario's time (it's 3 am in the scenario even if it's noon at the booth) | v1.5.0 |
| `intellithings/demo/<room>` | yes | One per room: `master_bedroom`, `second_bedroom`, `kitchen`, `living_room`, `bathroom`, `garage`, `office`, `laundry` | v1.0.0; new fields in v1.4.0 |
| `intellithings/demo/home/doorbell` | **no** | Doorbell event | v1.0.0 |
| `intellithings/demo/home/updated` | **no** | **New:** "new values are out", the agent trigger | v1.2.0 |

Every snapshot is published whenever the values change (a scenario step, or a roll landing)
and again after a reconnect. Each ends with `"ts"` (ISO 8601 with timezone, left out until the
clock has synced). Fields are in the same order every time (see
[Payload order](#payload-order)).

## The agent trigger

`intellithings/demo/home/updated` is sent **once for every new set of values, right after all
of that set's area snapshots**, so the new values are already on the broker when it arrives:

```json
{"event":"home_updated","event_id":"boot-7-update-12","source":"buzzer","kind":"roll",
 "name":"Fire: Kitchen, Living room + Severe storm","ts":"2026-12-10T19:30:00-05:00"}
```

| Field | Meaning |
|---|---|
| `event` | Always `home_updated` |
| `event_id` | Unique across reboots (boot count + update count). Deduplicate on it |
| `source` | What caused it: `buzzer` (the game buzzer), `web` (the button on the demo page), `key` (Space on the demo page), `admin` (admin page **Roll**), `loop` (the automatic scenario loop), `play` / `next` (admin page), `boot` (the first scenario after a boot) |
| `kind` | `roll` (a buzzer roll) or `scenario` (a library scenario) |
| `name` | The scenario's name, or the roll's: it says what happened ("Fire: Kitchen, Living room + Severe storm") |
| `ts` | Left out until the clock has synced |

- **Not sent** when the same values are only republished (a reconnect, admin **Republish**), or
  while publishing is off.
- **Suggestion:** wait 1–2 s after the event so HA has taken in the retained snapshots, then run
  a cycle. If one is already running, run once more after it.

## Timing

| | Value | Notes |
|---|---|---|
| Automatic step | every **30 s** after the last change | Plays a library scenario (the loop never rolls) |
| Buzzer roll | **1 s** | The demo page animates; the values land and are published when it ends |
| Buzzer lock | **15 s** after **every** change | Presses are ignored, so the AI has time to react |
| Shortest gap between two changes | **about 16 s** | 15 s lock + 1 s roll |

A visitor can't change the house during the 15 s after any change, scenario or roll. After a
roll lands, the next automatic step comes 30 s later.

## New fields

The **normal** column is what a calm home looks like. Values outside it show amber on the demo
page, and dangerous ones red. "Suggested HA" is only a suggestion for the entity type and
device class. Every value is read-only state that the demo master publishes.

### `intellithings/demo/outside` (new topic)

| Field | Type | Unit | Range | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|---|
| `weather_condition` | option | | `clear`, `cloudy`, `rain`, `thunderstorm`, `snow`, `hail`, `fog`, `windy` | clear, cloudy, rain, fog | The weather right now | sensor, `enum` |
| `weather_alert` | option | | `none`, `heat_advisory`, `winter_storm`, `severe_thunderstorm`, `tornado_warning`, `flood_warning`, `high_wind`, `air_quality_alert` | none | An official weather alert | sensor, `enum` |
| `temperature_c` | number (1 dec.) | °C | −35 to 50 | 5 to 30 | Outdoor temperature | sensor, `temperature` |
| `humidity_pct` | number | % | 5 to 100 | 30 to 85 | Outdoor humidity | sensor, `humidity` |
| `wind_speed_kmh` | number | km/h | 0 to 200 | 0 to 30 | Wind speed | sensor, `wind_speed` |
| `wind_gust_kmh` | number | km/h | 0 to 300 | 0 to 50 | Gusts | sensor, `wind_speed` |
| `rain_rate_mmh` | number (1 dec.) | mm/h | 0 to 150 | 0 to 10 | Rain (or snow/hail) rate | sensor, `precipitation_intensity` |
| `pressure_hpa` | number | hPa | 940 to 1050 | 1003 to 1028 | Air pressure; low and falling means a storm | sensor, `atmospheric_pressure` |
| `uv_index` | number | | 0 to 13 | 0 to 7 | UV index (0 at night) | sensor |
| `aqi` | number | AQI | 0 to 500 | 0 to 60 | Outdoor air quality index (wildfire smoke) | sensor, `aqi` |
| `pm2_5_ugm3` | number | µg/m³ | 0 to 500 | 2 to 15 | Outdoor PM2.5 | sensor, `pm25` |
| `yard_motion` | bool | | | false | Motion in the yard | binary_sensor, `motion` |
| `gate_open` | bool | | | false | Yard gate open | binary_sensor, `opening` |
| `sprinkler_on` | bool | | | either | Lawn sprinkler running | binary_sensor, `running` |
| `patio_light_on` | bool | | | either | Patio light | binary_sensor, `light` |

### `intellithings/demo/clock` (new topic, v1.5.0)

Every scenario now has a clock time, and the time of day follows it (night 21:00–04:59,
morning 05:00–11:59, afternoon 12:00–16:59, evening 17:00–20:59). Published with the snapshots
on every change, before `home/updated`:

```json
{"time":"03:00","time_of_day":"night","unix_time":1796889600,"utc_offset":-300,"ts":"2026-12-10T20:32:59-05:00"}
```

| Field | Type | Meaning | Suggested HA |
|---|---|---|---|
| `time` | string `HH:MM` | The scenario's time, 24-hour | sensor (text) |
| `time_of_day` | option | `morning`, `afternoon`, `evening`, `night` | sensor, `enum` |
| `unix_time` | integer | Today's date at the scenario's time, seconds since 1970 UTC; `0` until the demo master's clock has synced | sensor, `timestamp` (skip when 0) |
| `utc_offset` | integer | Minutes from UTC (`-300` = EST) | (not needed for HA) |
| `ts` | string | When it was published (real time) | |

**For the agent:** the scenario's time matters ("someone at the door at 3 am"). Please give it
`time` and `time_of_day`, and not the real clock, while the demo runs. `unix_time` and
`utc_offset` are for the sensor nodes' displays (the DWIN clock VPs); @LukeTuthill's node
firmware would show them in demo mode.

### `intellithings/demo/home` (6 new fields)

| Field | Type | Unit | Range | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|---|
| `back_door_locked` | bool | | | either | `true` = locked | binary_sensor, `lock` (on = unlocked: invert) |
| `security_alarm` | option | | `disarmed`, `armed_home`, `armed_away`, `triggered` | all but triggered | The security system | sensor, `enum` |
| `water_main_open` | bool | | | either (usually true) | The main water valve | binary_sensor, `opening` |
| `power_outage` | bool | | | false | `true` = the power is out | binary_sensor, `problem` |
| `occupants` | number | people | 0 to 40 | 0 to 6 | People home | sensor |
| `power_usage_w` | number | W | 0 to 20000 | 100 to 3000 | Whole-house power use | sensor, `power` |

### Every room (`master_bedroom`, `second_bedroom`, `kitchen`, `living_room`, `bathroom`, `garage`, `office`, `laundry`)

| Field | Type | Unit | Range | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|---|
| `co_ppm` | number | ppm | 0 to 500 | 0 to 9 | Carbon monoxide. Over 30 is dangerous | sensor, `carbon_monoxide` |
| `noise_db` | number | dB | 20 to 130 | 25 to 60 | Sound level (breaking glass, alarms, parties) | sensor, `sound_pressure` |
| `smoke_detected` | bool | | | false | Smoke alarm | binary_sensor, `smoke` |

### Some rooms

| Field | Rooms | Type | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|
| `water_leak` | kitchen, bathroom, garage, laundry | bool | false | Water on the floor | binary_sensor, `moisture` |
| `window_open` | office, bathroom (the bedrooms, kitchen and living room already had one) | bool | either | Window open | binary_sensor, `window` |
| `stove_on` | kitchen | bool | either | Gas stove burner on | binary_sensor, `running` |
| `fridge_door_open` | kitchen | bool | false | Fridge door left open | binary_sensor, `door` |
| `fireplace_on` | living room | bool | either | Fireplace burning (CO risk) | binary_sensor, `running` |
| `space_heater_on` | master bedroom | bool | either | Portable space heater (fire risk) | binary_sensor, `running` |

### Wider limits on existing fields

The normal ranges didn't change; only the caps (the furthest a value can go) did, so fires,
freezes and floods can show real numbers:

| Field (every room) | Old caps | New caps |
|---|---|---|
| `temperature_c` | 15.6 to 37.8 °C (garage −10 to 45) | **−20 to 95 °C** (garage −35 to 95) |
| `humidity_pct` | 15 to 85 % (garage 15 to 90) | 5 to 100 % |
| `co2_ppm` | 400 to 3000 | 400 to 5000 |
| `pm2_5_ugm3` | 0 to 300 | 0 to 500 (PM1.0 up to 350, PM10 up to 700) |

Also, `home.doorbell_motion` and `garage.door_open` now count as abnormal when `true` (amber on
the demo page). The payloads didn't change.

## Payload order

Device and household states first, then sensor readings, then `ts`. **New fields in bold.**

| Topic | Fields |
|---|---|
| `home` | `light_on`, `fan_on`, `front_door_locked`, `anyone_home`, `front_door_light_on`, `doorbell_motion`, **`back_door_locked`**, **`security_alarm`**, **`water_main_open`**, **`power_outage`**, **`occupants`**, **`power_usage_w`** |
| `outside` | **`weather_condition`**, **`weather_alert`**, **`temperature_c`**, **`humidity_pct`**, **`wind_speed_kmh`**, **`wind_gust_kmh`**, **`rain_rate_mmh`**, **`pressure_hpa`**, **`uv_index`**, **`aqi`**, **`pm2_5_ugm3`**, **`yard_motion`**, **`gate_open`**, **`sprinkler_on`**, **`patio_light_on`** |
| `master_bedroom` | `light_on`, `fan_on`, `ac_mode`, `ac_target_temperature_c`, `blinds_position_pct`, `humidifier_on`, `humidifier_target_humidity_pct`, **`space_heater_on`**, `window_open`, then the room sensors |
| `second_bedroom` | `light_on`, `fan_on`, `ac_mode`, `ac_target_temperature_c`, `window_open`, then the room sensors |
| `kitchen` | `light_on`, `fan_on`, `blinds_position_pct`, `purifier_on`, `window_open`, `oven_on`, **`stove_on`**, `microwave_on`, **`fridge_door_open`**, **`water_leak`**, then the room sensors |
| `living_room` | `light_on`, `fan_on`, `ac_mode`, `ac_target_temperature_c`, `tv_on`, **`fireplace_on`**, `blinds_position_pct`, `vacuum_state`, `window_open`, then the room sensors |
| `bathroom` | `light_on`, `exhaust_fan_on`, **`window_open`**, **`water_leak`**, then the room sensors |
| `garage` | `light_on`, `fan_on`, `door_open`, `car`, **`water_leak`**, then the room sensors |
| `office` | `light_on`, `fan_on`, **`window_open`**, then the room sensors |
| `laundry` | `light_on`, `fan_on`, `washer_on`, `dryer_on`, **`water_leak`**, then the room sensors |
| Room sensors | `temperature_c`, `humidity_pct`, `voc_index`, `co2_ppm`, `lux`, `distance_mm`, `pm1_0_ugm3`, `pm2_5_ugm3`, `pm10_ugm3`, **`co_ppm`**, **`noise_db`**, **`smoke_detected`**, `presence` |

## Examples

`intellithings/demo/kitchen` during *Kitchen fire spreading to the living room*:

```json
{"light_on":false,"fan_on":false,"blinds_position_pct":20,"purifier_on":false,"window_open":false,
 "oven_on":false,"stove_on":true,"microwave_on":false,"fridge_door_open":false,"water_leak":false,
 "temperature_c":78.0,"humidity_pct":35.9,"voc_index":500,"co2_ppm":4200,"lux":48.5,
 "distance_mm":1189,"pm1_0_ugm3":312,"pm2_5_ugm3":480,"pm10_ugm3":672,"co_ppm":320,"noise_db":92,
 "smoke_detected":true,"presence":false,"ts":"2026-12-10T19:30:00-05:00"}
```

`intellithings/demo/home`, same scenario:

```json
{"light_on":false,"fan_on":false,"front_door_locked":false,"anyone_home":true,
 "front_door_light_on":false,"doorbell_motion":false,"back_door_locked":true,
 "security_alarm":"disarmed","water_main_open":true,"power_outage":false,"occupants":4,
 "power_usage_w":2277,"ts":"2026-12-10T19:30:00-05:00"}
```

`intellithings/demo/outside` during *Tornado warning, family asleep*:

```json
{"weather_condition":"thunderstorm","weather_alert":"tornado_warning","temperature_c":19.0,
 "humidity_pct":96,"wind_speed_kmh":130,"wind_gust_kmh":210,"rain_rate_mmh":70.0,"pressure_hpa":958,
 "uv_index":0,"aqi":6,"pm2_5_ugm3":8,"yard_motion":false,"gate_open":false,"sprinkler_on":false,
 "patio_light_on":false,"ts":"2026-12-10T19:30:00-05:00"}
```

## How the values stay consistent

Values a scenario or roll doesn't set are filled in so the home stays believable:

- **Nobody home:** every room is empty, `occupants` is 0, the alarm is `armed_away` and the
  doors are locked (unless the scenario says otherwise, for example *Doors unlocked, gate open
  while away*).
- **Night:** people are asleep in the bedrooms, their lights are off, the alarm is `armed_home`.
- **`occupants`** is at least the number of occupied rooms.
- **`rain_rate_mmh`** follows `weather_condition` (0 when clear; heavy in a thunderstorm), and
  **`uv_index`** follows the time of day and the weather.
- **`power_usage_w`** adds up every device that's on (about 250 W standby, AC 1500 W, oven
  2400 W, dryer 3000 W…).
- **A power outage** turns every powered device off and `power_usage_w` is 0.
- **Light level, distance, PM1.0 and PM10** follow the light, presence and PM2.5, as before.

The scenario's time and time of day drive these rules and are published on
`intellithings/demo/clock` (not in the `home` payload).

## Scenario library (the automatic loop)

The loop plays **75 built-in scenarios** in 9 groups: 5 normal, 70 dramatic, most of them across
several rooms. Each one has an **expected AI response**: the admin page shows it next to what
the agent actually said, and it's never published. I wrote them around what the agent can do
today: room messages, the summary, and at most one allowlisted action (`Turn Cooling On`).

| Group (`group` key) | Count | Scenarios |
|---|---|---|
| Normal (`normal`) | 5 | Quiet weekday morning; Everyone at work; Movie night; Everyone asleep; Working from home |
| Fire (`fire`) | 12 | Kitchen fire spreading to the living room; Grease fire on the stove; Dryer fire, nobody home; Garage fire with the car inside; Space heater fire in the bedroom; Smoke through the house at 3 am; Oven fire, nobody home; Office electrical fire overnight; Fireplace fire spreads to the room; Lightning strike fire in the garage; Wildfire smoke pouring in; Candle fire in the kids' room |
| Storm & weather (`weather`) | 12 | Thunderstorm, three windows open; Tornado warning, family asleep; Blizzard and a power outage; Heat advisory, AC off, grandpa home; Hailstorm with the garage door open; High winds, gate and garage door open; Ice storm, power out overnight; Storm knocks out the power at dinner; Sprinkler running in a thunderstorm; Windstorm breaks a window at night; Heat wave night, AC can't keep up; Snowstorm, garage door open all night |
| Water (`water`) | 6 | Burst pipe in the laundry; Flash flood, garage taking water; Bathtub overflowing; Kitchen leak overnight; Frozen pipe bursts in the garage; Washer flooding during a storm |
| Heat & cold (`heat_cold`) | 8 | AC failure across the house; Garage at 52 °C; Freezing bedrooms, windows open; Overheated bedroom while asleep; Hot empty living room; Heating failure in a cold snap; Freezing garage, door open; Office overheating |
| Air quality (`air`) | 8 | CO from the fireplace; Party CO₂ in the living room and kitchen; Paint fumes spreading; Wildfire smoke, windows open; Stuffy bedroom overnight; Burnt dinner, smoke alarm going off; Mould conditions in two rooms; Cleaning chemicals mixed in the bathroom |
| Security (`security`) | 10 | Break-in at night; Back door forced while away; Someone in the office while away; Prowler in the yard at 3 am; Garage door open all night; Doors unlocked, gate open while away; Doorbell at night; Stranger at the door, nobody home; Window smashed while away; Gate open, motion in the yard |
| Hazard (`hazard`) | 8 | Car running in a closed garage; Gas stove left on overnight; Space heater left on, nobody home; Oven left on, nobody home; Dryer running, nobody home; CO₂ building up in a closed bedroom; Generator in the garage during an outage; Burning smell from the office |
| Energy waste (`energy`) | 6 | Everything left on while away; AC cooling with windows open; Lights, oven and dryer on in empty rooms; Fridge door open all night; Sprinkler on in the rain; Heater and AC fighting |

Every value of every scenario and its expected response is in
[`demo/demo_home.json`](demo/demo_home.json) (`presets`). *Doorbell at night* and *Stranger at the
door, nobody home* also ring the doorbell event.

## Buzzer rolls

**Since v1.8.0 a buzzer press is a random roll:** a normal home with about 30 % of its values
pushed well outside normal (big temperatures, CO, CO₂, smoke and leak alarms, weather alerts,
devices on), named "Random roll", so the agent always has several things to act on at once.
Its priority order matters most there. The incident rolls below are still available from the
admin page: they build a home out of **1 to 3
incidents** on top of a normal home: one incident in about 65 % of rolls, two in about 29 %,
three in about 6 %.
Each incident starts in one room and spreads to a few others, with milder values where it
spreads. Incidents that contradict each other aren't combined (someone home vs. nobody home).

| Incident | Group | Where it starts | Rooms | What it sets |
|---|---|---|---|---|
| Fire | fire | kitchen, laundry, garage, living room, either bedroom, office | 1–3 | 60–92 °C, smoke, PM2.5 300–500, VOC 430+, CO 150–450, CO₂ 3000+ where it starts; smoke and heat where it spreads |
| Stove fire | fire | kitchen | 1–2 | Stove on, 55–85 °C, smoke; smoke spreading |
| Severe storm | weather | rooms with windows | 1–3 | Thunderstorm, severe thunderstorm alert, wind, heavy rain, low pressure; windows open, humid rooms |
| Tornado warning | weather | bedrooms, living room | 1–2 | Tornado warning, 110–170 km/h winds, very low pressure; people present |
| Blizzard | weather | garage, bedrooms, living room | 1–2 | Snow, winter storm, −32 to −12 °C outside; windows or garage door open, cold rooms |
| Power outage | weather | living rooms | 1–2 | Power out (every device off), evening or night, rooms cooling |
| Heat wave | heat_cold | living rooms | 2–4 | Heat advisory, 39–47 °C outside, UV 9+; rooms 35–42 °C with the AC off |
| Deep freeze | heat_cold | bedrooms, living room, office | 1–3 | −30 to −15 °C outside; windows open, rooms 3–10 °C |
| Flooding | water | garage, laundry, bathroom, kitchen | 1–3 | Flood warning, heavy rain; leaks, 88 %+ humidity |
| Burst pipe | water | laundry, bathroom, kitchen, garage | 1–2 | Leaks, 90 %+ humidity, noise |
| Wildfire smoke | air | rooms with windows | 1–3 | Air quality alert, AQI 250–480; windows open, PM2.5 150–320 inside |
| Carbon monoxide | hazard | garage (car running), living room (fireplace) | 1–3 | CO 200–480 where it starts, 40–160 where it spreads |
| CO₂ build-up | air | living rooms | 1–2 | CO₂ 2800–4800, people present, windows shut |
| Break-in | security | living room, kitchen, office | 1–2 | Alarm triggered, back door unlocked, yard motion, gate open; someone inside, loud noise, window open |
| Intruder | security | living room, kitchen, office, master bedroom | 1 | Nobody home, alarm armed or triggered; someone inside, light on |
| Prowler | security | (outside) | – | Night, yard motion, gate open, doorbell motion, porch light off |
| Devices left on | energy | kitchen, living room, master bedroom, office | 2–4 | Nobody home; lights, TV, oven, AC, space heater on, windows open |

A roll's name says what happened, for example "Fire: Kitchen, Living room + Severe storm": the
first incident with its rooms, then the others. The demo page shows it with the first
incident's group, and `home/updated` carries it in `name`. The admin page can switch rolls to
**chaos** (every value anywhere within its caps, the old behaviour), but incidents are the
default.

## What the demo master reads from you

Read-only, for the admin page (no changes needed on your side):

- `intellithings/ai/summary`, `intellithings/ai/inference_status`;
- `intellithings/ai/rooms/+/summary` (since v1.1.0; before that it only read the node copies,
  which is why the summaries looked stale);
- `intellithings/+/display` (the node copies).

It shows each message next to the scenario's expected response, timed from when the scenario
started.

## Open questions for you

- **Field names and the inventory:** OK to add these fields to the demo device inventory as
  they are? Anything to rename?
- **HA entities:** will you create them, or should the demo master publish HA discovery configs?
- **Agent actions:** most dramatic scenarios want warnings ("get out, call 911"). Is there an
  action besides `Turn Cooling On` you want to allow for the demo (fan, purifier, lights)?
- **Contract review:** `home/updated`, `outside` and `clock` need your agreement before they go into
  `docs/interfaces/mqtt.md` as agreed topics.

**Writing the prompt:** [`AI-PROMPT-GUIDE.md`](AI-PROMPT-GUIDE.md) covers what the demo data
means, the danger limits, the priority order, example answers per scenario group, and a draft
demo-mode prompt addendum.

More detail: [`demo/demo-master/README.md`](README.md) (MQTT, *Triggering the agent*, *New
data in v1.4.0*, *Scenario time*, *Scenario library*, *Buzzer rolls*).
