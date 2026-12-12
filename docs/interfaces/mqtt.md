# MQTT topics and payloads

> Historical demo planning update: [the demo device inventory](../../ai/docs/demo-device-inventory.md) proposes separate room topics. The proposed demo section below predates that handoff and still needs synchronization; existing node and emulator contracts are unchanged.

> **Status: agreed (Oct 4).** This file is **the single list of every MQTT topic** used in
> IntelliThings. Add a topic here before anyone publishes to it. Changes need review from the
> Software lead (@LukeTuthill) and the AI lead (@ProgrammingJohn).

**Broker:** Mosquitto in its own Docker container on the HA Pi, **`192.168.1.2:1883`**
(`ai/deployment/mosquitto/`):
- Login required; anonymous connections are off. Any logged-in user can use every topic.
- Plain MQTT, no TLS: for the team LAN only.
- `homeassistant.local` doesn't resolve on the team network, so use the IP.

## All topics

| Topic | Publisher → subscriber | QoS | Retained | Payload | Section |
|---|---|---|---|---|---|
| `intellithings/<node_id>/sensors` | node → HA | 0 | no | Sensor snapshot JSON | [Node topics](#node-topics) |
| `intellithings/<node_id>/status` | node → HA (Last Will) | 1 | **yes** | `online` / `offline` | [Node topics](#node-topics) |
| `intellithings/<node_id>/display` | AI pipeline (via HA) → node | 1 | **yes** | AI message JSON | [AI message](#ai-message-display) |
| `intellithings/ai/summary` | AI pipeline (via HA) → HA dashboard | 1 | **yes** | Overall summary JSON | [AI topics](#ai-topics-intellithingsai) |
| `intellithings/ai/inference_status` | AI pipeline (via HA) → HA dashboard | 1 | **yes** | Thinking status JSON | [AI topics](#ai-topics-intellithingsai) |
| `intellithings/emulator/status` | emulator → anyone | 1 | **yes** | `online` / `offline` | [Emulator](#reserved-intellithingsemulator) |
| `intellithings/emulator/state` | emulator → anyone | 0 | **yes** | Emulator status JSON | [Emulator](#reserved-intellithingsemulator) |
| `intellithings/emulator/cmd` | anyone → emulator | 1 | **no** | Command JSON | [Emulator](#reserved-intellithingsemulator) |
| `intellithings/emulator/demo/state` *(experimental)* | emulator → anyone | 1 | **yes** | Demo state JSON | [Emulator](#reserved-intellithingsemulator) |
| `intellithings/emulator/demo/home` *(experimental)* | emulator → anyone | 1 | **yes** | Demo-home values JSON | [Emulator](#reserved-intellithingsemulator) |
| `intellithings/emulator/demo/<node_id>/sensors` *(experimental)* | emulator → anyone | 1 | **yes** | Sensor snapshot JSON | [Emulator](#reserved-intellithingsemulator) |
| `intellithings/demo/status` *(proposed)* | demo master → anyone | 1 | **yes** | `online` / `offline` | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `intellithings/demo/state` *(proposed)* | demo master → nodes, HA | 1 | **yes** | Demo state JSON | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `intellithings/demo/home` *(proposed)* | demo master → HA | 1 | **yes** | Demo-home values JSON | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `intellithings/demo/<node_id>/sensors` *(proposed)* | demo master → node | 1 | **yes** | Sensor snapshot JSON | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `intellithings/demo/home/updated` *(proposed)* | demo master → AI pipeline | 1 | **no** | New-values event JSON (agent trigger) | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `intellithings/demo/outside` *(proposed)* | demo master → HA | 1 | **yes** | Weather and yard JSON | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `intellithings/demo/clock` *(proposed)* | demo master → HA, nodes | 1 | **yes** | Scenario time JSON | [Demo mode](#proposed-intellithingsdemo-demo-mode) |
| `homeassistant/<component>/<unique_id>/config` | setup script → HA | 1 | **yes** | HA MQTT discovery config | [HA discovery](#home-assistant-discovery-homeassistant) |

**Reserved namespaces:** `intellithings/ai/#` and `intellithings/emulator/#`, plus
`intellithings/demo/#` for demo mode ([proposed](#proposed-intellithingsdemo-demo-mode)). A
`<node_id>` must never be `ai`, `emulator` or `demo`.

## Node topics

Every sensor node, real or emulated, uses the same three topics under its node ID.

- **`status`** is the node's MQTT **Last Will** (`offline`, retained). The node publishes
  `online` (retained) every time it connects. HA uses it as the availability topic, so a dropped
  node shows as unavailable immediately.
- **`display`** is retained, so a node that reboots shows the latest message again. The node
  subscribes after every (re)connect.
- **`<node_id>`**: real nodes derive it from the chip's MAC (one firmware image for every node).
  The emulator uses `emu-kitchen`, `emu-bedroom` and `emu-living-room`; the `emu-` prefix
  always marks emulated data.
- **The three real nodes go in the kitchen, the bedroom and the living room.**

### Sensor snapshot: `…/sensors`

```json
{"node_id":"emu-kitchen","temperature_c":22.4,"humidity_pct":41.2,"voc_index":112,
 "co2_ppm":684,"lux":312.5,"distance_mm":1180,"pm1_0_ugm3":3,"pm2_5_ugm3":5,
 "pm10_ugm3":7,"presence":true,"ts":"2026-09-27T14:05:00-04:00"}
```

| Field | Type | Unit | Range | Source |
|---|---|---|---|---|
| `node_id` | string | — | — | same as in the topic |
| `temperature_c` | number, 1 decimal | **°C** | 0–50 | SHT41 |
| `humidity_pct` | number, 1 decimal | %RH | 0–100 | SHT41 |
| `voc_index` | integer | index | 1–500 (≈100 = typical) | SGP40 |
| `co2_ppm` | integer | ppm | 400–5000 | SCD41 |
| `lux` | number, 1 decimal | lux | 0–65535 | BH1750 |
| `distance_mm` | integer | mm | 30–1200 | VL53L0X |
| `pm1_0_ugm3` | integer | µg/m³ | 0–500 | PMS5003 |
| `pm2_5_ugm3` | integer | µg/m³ | 0–500 | PMS5003 |
| `pm10_ugm3` | integer | µg/m³ | 0–500 | PMS5003 |
| `presence` | boolean | — | — | LD2410C OUT pin |
| `ts` | string, ISO 8601 with offset | — | — | node clock (SNTP); **omitted until the clock has synced** |

- **Temperatures are always °C over MQTT.** Showing °F is a display setting only
  ([`display-vp-map.md`](display-vp-map.md)).
- The SCD41 also measures temperature and humidity. They're **not** published, to avoid
  duplicate readings; `temperature_c` and `humidity_pct` always come from the SHT41.
- Every snapshot carries every field. Consumers should tolerate a missing `ts`.
- **Publish interval: not yet agreed for real nodes.** The emulator publishes **every 3 s, even
  when values are unchanged**.

## AI message: `…/display`

```json
{"text":"Warm; ventilation recommended","ts":"2026-10-18T12:00:00+00:00"}
```

- **`text`** (string, required): shown in the display's AI section until a different text
  arrives (no timeout).
- **`ts`** (string, optional): when the message was generated, ISO 8601 with offset. The pipeline
  sends UTC (`+00:00`).
- **Publishing an empty retained payload clears the topic.**
- **Sender:** the AI pipeline publishes through HA's `mqtt.publish` service after each successful
  run. Node-to-room routing is in `ai/config/display_nodes.json`, which lists the emulator's IDs
  today. **Real node IDs have to be added there.**
- **Length:**
  - The pipeline currently sends **room messages of at most 60 characters** (3–6 words).
  - **How much the DWIN AI section can show is still being tested** ([`display-vp-map.md`](display-vp-map.md#ai-message-length-needs-testing)). The final limit goes here once it's measured.
  - The emulator accepts at most 400 bytes of text in a 512-byte payload; the pipeline keeps
    device payloads within that.

## AI topics: `intellithings/ai/#`

Published by the AI pipeline through HA after each run, for HA dashboard cards. **Nodes don't
subscribe to these yet.**

| Topic | Payload | Notes |
|---|---|---|
| `intellithings/ai/summary` | `{"text":"…","ts":"<ISO 8601>"}` | Overall summary, at most 255 characters |
| `intellithings/ai/inference_status` | `{"state":"start thinking","ts":"…"}` or `{"state":"stop thinking","ts":"…"}` | Set by the pipeline (not the model) around each run, including failures. "Stop" means not running, not "succeeded". Use `ts` to spot a stale flag after a crash |

> **Open discussion:** should the nodes subscribe to `intellithings/ai/inference_status` and
> show the display's "thinking" line? If so, which text should it show?

### Software handoff: whole-home summary

Connect to the project Pi broker at `192.168.1.2:1883` using the team's MQTT
credentials, and subscribe to **`intellithings/ai/summary`** at QoS 1. Parse the
UTF-8 JSON `text` field for display and `ts` for the generation time (ISO 8601 UTC).
The message is retained, so subscribing after a reconnect returns the latest summary.
The current timer runs approximately every five minutes; each successful cycle
publishes a new summary. A failed cycle leaves the previous retained message intact,
so use `ts` to detect stale text. Duplicate delivery is possible with QoS 1.

Example payload (illustrative):

```json
{"text":"Kitchen occupied; air quality is good across the home.","ts":"2026-12-06T19:20:00+00:00"}
```

This is the whole-home topic; `intellithings/<node_id>/display` carries that node's
room summary. HA exposes the home summary as `sensor.ai_summary_overall` and also
updates the legacy helper `input_text.ai_summary_overall`.

## AI room summaries and inference status

The AI pipeline publishes the following at QoS 1 with retention:

| Topic | Payload |
|---|---|
| `intellithings/ai/summary` | `{"text":"Overall assessment","ts":"<ISO8601>"}` |
| `intellithings/ai/rooms/<room_key>/summary` | `{"text":"Room assessment","ts":"<ISO8601>"}` |
| `intellithings/ai/inference_status` | `{"state":"start thinking","ts":"<ISO8601>"}` or `stop thinking` |

Room keys come from the areas in fresh HA context, normalized to lowercase with
underscores (for example `Second Bedroom` becomes `second_bedroom`). Subscribe to
`intellithings/ai/rooms/+/summary` for every room. Room text is at most 60 characters;
overall text is at most 255. Configured displays receive copies of their room's
summary. Consumers should check `ts`: a failed cycle leaves retained summaries
unchanged. See [HA entity setup](../../ai/deployment/home_assistant/README.md).

## Demo requested-state helpers (intent only)

| Topic | Payload | Meaning |
|---|---|---|
| `intellithings/demo/requests/<room>/<field>` | `on` / `off`, an enum string, or a numeric string | Requested helper state, not an observed device state |
| `intellithings/ai/intents/<room>` | `{"text":"Requested …","ts":"<ISO8601>"}` | Latest confirmed AI request for the room |

Both use QoS 1 and retention. The initial latest-request message can contain only
`{"text":"No AI request recorded"}`. These topics do not command the demo master
or physical devices. Requests persist across scenario changes. Room keys here
follow the demo inventory (`master_bedroom`), while AI summary room keys follow
HA areas (`bedroom`). See [helper setup](../../ai/deployment/home_assistant/README.md).

## Reserved: `intellithings/emulator/#`

Used only by the emulator ESP32's control channel (see `ai/emulator/README.md`). Real nodes
mustn't publish or depend on anything under it.

| Topic | Direction | Notes |
|---|---|---|
| `intellithings/emulator/status` | emulator → broker | `online` / `offline`, retained, Last Will |
| `intellithings/emulator/state` | emulator → broker | retained JSON status, every 3 s and after each command |
| `intellithings/emulator/cmd` | anyone → emulator | JSON command, **not retained**. A retained command is ignored on reconnect |
| `intellithings/emulator/demo/state` | emulator → broker | *Experimental (v2.1.0).* Retained demo-mode state: mode, loop, current preset or roll, timers |
| `intellithings/emulator/demo/home` | emulator → broker | *Experimental.* Retained values for the whole demo home, grouped by area |
| `intellithings/emulator/demo/<node_id>/sensors` | emulator → broker | *Experimental.* Retained; the [`…/sensors`](#sensor-snapshot-sensors) schema for each node's demo room (`emu-kitchen`, `emu-bedroom`, `emu-living-room`) |

The emulator's **demo mode** is a test stand-in for the demo master. With it the AI team can
build HA entities and agent behaviour for demo mode before the real demo master exists.
- **Publishing:** off after every boot; turned on from the emulator's panel or a `demo` command.
- **Not the agreed demo topics:** the payloads and the 61-entity demo home are a draft. Full
  payloads: `ai/emulator/GUIDE.md` (*Demo mode over MQTT and HTTP*); entities and caps:
  `ai/emulator/esp32_c3_emulator/demo/demo_home.json`.
- **Once `intellithings/demo/#` is agreed,** these payloads should follow it.

## Proposed: `intellithings/demo/#` (demo mode)

> **Proposed, not agreed.** For the ECE SPARK demo mode ([`demo/README.md`](../../demo/README.md)).
> Published by the **demo master** (ESP32-C3, @spicybutter). Needs agreement from the Software
> and AI leads before anyone builds against it; payload fields marked TBD.

| Topic | Publisher → subscriber | QoS | Retained | Payload |
|---|---|---|---|---|
| `intellithings/demo/status` | demo master → anyone (Last Will) | 1 | **yes** | `online` / `offline` |
| `intellithings/demo/state` | demo master → nodes, HA | 1 | **yes** | Demo mode (off / scenario / random), current scenario ID and name, `ts` — fields TBD |
| `intellithings/demo/home` | demo master → HA | 1 | **yes** | Values for every demo-home entity, inside and outside — format TBD (follows the entity list in [`ha-entities.md`](ha-entities.md)) |
| `intellithings/demo/<node_id>/sensors` | demo master → that node | 1 | **yes** | **Same schema as [`…/sensors`](#sensor-snapshot-sensors)** (°C), for the node's own room; the node shows it on its DWIN display |

- The AI messages don't change: the agent keeps publishing to `intellithings/<node_id>/display`
  and `intellithings/ai/summary`.
- The demo master never calls the LLM; HA automations decide when the agent runs.
- **Agent trigger (proposed Dec 6, built in demo master v1.2.0):** `intellithings/demo/home/updated`,
  QoS 1, **not retained**, sent once right after the area snapshots of every new set of values
  (a buzzer roll landing, a loop step), e.g.
  `{"event":"home_updated","event_id":"boot-7-update-12","source":"buzzer","kind":"roll","name":"Random roll #4","ts":"…"}`.
  Fields: [`demo/demo-master/README.md`](../../demo/demo-master/README.md#triggering-the-agent).
  Needs the AI lead's agreement.
- **Outside area and new fields (proposed Dec 10, built in demo master v1.4.0):**
  `intellithings/demo/outside` (retained, the weather and the yard) and new fields in the room
  and `home` payloads (smoke, carbon monoxide, noise, water leaks, alarm, power outage…). List:
  [`demo/demo-master/README.md`](../../demo/demo-master/README.md#new-data-in-v140). Not in the
  AI team's demo device inventory yet; needs the AI lead's agreement and HA entities.
- **Scenario time (proposed Dec 10, built in demo master v1.5.0):** `intellithings/demo/clock`,
  retained, `{"time":"03:00","time_of_day":"night","unix_time":1796889600,"utc_offset":-300,"ts":"…"}`.
  `unix_time` (today at the scenario's time, `0` until synced) and `utc_offset` map straight to
  the DWIN clock VPs `0x1020–0x1022`, so a node in demo mode can show the scenario's time.
  Fields: [`demo/demo-master/README.md`](../../demo/demo-master/README.md#scenario-time). Needs
  the Software and AI leads' agreement.
- **Draft payloads to start from:** the emulator's experimental demo-mode stand-in already
  publishes a full version of `state`, `home` and `<node_id>/sensors` under
  [`intellithings/emulator/demo/#`](#reserved-intellithingsemulator) (format:
  `ai/emulator/GUIDE.md`, *Demo mode over MQTT and HTTP*). Agreeing on these topics can start
  from those fields; the emulator then follows whatever is agreed.

## Home Assistant discovery: `homeassistant/…`

HA creates MQTT entities from retained discovery configs on
`homeassistant/<component>/<unique_id>/config`.

- **`ai/deployment/home_assistant/register_emulator.py`** writes them for the emulator's 30
  sensor entities. **It's a temporary arrangement:** it reads the emulator's aggregate
  `intellithings/emulator/state` topic, not the per-node `…/sensors` topics. **Real nodes need
  discovery configs on their own `…/sensors` and `…/status` topics.**
- The AI summary sensors are also registered as MQTT entities; see
  [`ha-entities.md`](ha-entities.md).


## Demo master v1.4.0 AI integration (December 11)

This implementation follows the supplied demo-master handoff. It records the
currently deployed AI integration; the cross-team contract review described at
the top of this document is still separate from that implementation.
The legacy proposed whole-house/node demo section above does not describe these
current room snapshots.

| Topic | Publisher → subscriber | QoS | Retained | Payload |
|---|---|---|---|---|
| `intellithings/demo/home` | demo master → HA/AI | 1 | yes | Household state, including alarm, outage, locks, occupants and power |
| `intellithings/demo/outside` | demo master → HA/AI | 1 | yes | Weather, outdoor temperature and yard observations |
| `intellithings/demo/<room>` | demo master → HA/AI | 1 | yes | Room observations, including smoke, CO, noise and applicable leak fields |
| `intellithings/demo/home/updated` | demo master → AI watcher | 1 | no | `home_updated` event with unique `event_id`, source, kind, name, optional ts |
| `intellithings/demo/home/doorbell` | demo master → subscribers | 1 | no | Doorbell event |
| `intellithings/ai/rooms/<room>/summary` | AI → HA/demo master | 1 | yes | `{text, ts}`; room text at most 130 characters |

See [the inventory](../../ai/docs/demo-device-inventory.md) for all new fields and
metric units. Snapshot `ts` is omitted until clock sync. Decode JSON by field name,
not ordering. The update event follows all area snapshots; deduplicate by event_id,
ignore retained triggers, debounce for two seconds, and coalesce a pending update
while an assessment runs. Reconnect republishes do not trigger a new assessment.
The shortest scenario gap is about 16 seconds. Demo work has a 12-second budget,
leaving time for debounce and bounded final status cleanup. A timeout is reported;
partial intent records are not silently retried. Prior demo states are not context
for independently generated scenarios. No time_of_day field is assumed.
