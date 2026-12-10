# Light bar: handoff

The WS2812B light bar (`led::NUM_LEDS` pixels, 26 today) under the display. **The animations are done; what's left is
feeding them real data over MQTT.** This doc is for whoever wires that up.

Status as of Dec 6, 2026: every state in the two design mockups (the "Light Bar" sheet and
the bar under each screen on the "Screen States" sheet) has a pattern. In the main firmware
only the sensor-, presence- and clock-driven ones trigger by themselves (Air Color in green,
Level Meter, Greeting, Night Light, Boot), plus Thinking and Unread from the hub's
`inference_status` and room summary topics. The [demo build](#demo-mode) also shows Fan
Speed and Mirror Lights from MQTT. Everything else is waiting for hub data.

## Where things are

| What | File |
|---|---|
| Show a state from your code | [`src/light_bar.rs`](src/light_bar.rs): `show`, `clear`, `clear_if`, plus `Pattern` and the colours |
| The animations themselves | [`companion-ui/src/lightbar.rs`](../dwin-fw/firmware/companion-ui/src/lightbar.rs) |
| Which pattern each screen state gets | [`companion-ui/src/director.rs`](../dwin-fw/firmware/companion-ui/src/director.rs) (`pattern_for`) |
| Feeding data to the display | [`src/display.rs`](src/display.rs) |
| Strip driver and length (`NUM_LEDS`) | [`src/led.rs`](src/led.rs) |
| Every state on the real strip | [`src/bin/light_bar_demo.rs`](src/bin/light_bar_demo.rs) |
| MQTT topics (the contract) | [`docs/interfaces/mqtt.md`](../../docs/interfaces/mqtt.md) |

`companion-ui` is shared with the `dwin-fw` companion node. A new `Pattern` also needs a
name in [`companion-node/src/status.rs`](../dwin-fw/firmware/companion-node/src/status.rs),
or that build fails.

```bash
# from software/firmware: cycle through every state on the strip (log names each one)
cargo run --release --bin light_bar_demo
# from software/dwin-fw/firmware/companion-ui: pattern tests, run on the PC
cargo test
```

Close any open serial monitor before flashing, or the port reports "Access is denied".

## States and their patterns

Names are the design's. Parameters are 0–1 unless they say otherwise.

| State | Pattern | Notes |
|---|---|---|
| Air Color | `Calm(colour)` | `GOOD` / `WARN` / `POOR` / `BAD`; dim glow, brightest in the centre |
| Level Meter | `Meter(fraction)` | green to 40 %, amber to 60 %, red after; director uses CO₂ ppm / 2000 |
| Point Room | `PointRoom { colour, slot, slots }` | one room's section, pulsing; room order not decided yet |
| Room Segments | `Rooms { colours, count, pulse }` | up to 4 rooms, dark gaps; `pulse` = bit per room that throbs |
| Unread | `Unread` | whole bar breathing teal |
| Thinking | `Thinking` | teal comet |
| Confirm (Action) | `Confirm` | warm sweep and fade, plays once (~5.5 s) |
| Fan Speed | `FanSpeed(level)` | dots move 2–20 px/s; 0 = still |
| Greeting | `Greeting` | white flare from the centre, plays once (~4 s) |
| Night Light | `Night` | faint orange, middle third |
| Sunrise | `Sunrise { secs }` | red centre spreading to warm white, then holds |
| Wind-down | `WindDown { secs }` | warm white dimming to faint orange, then holds |
| Countdown | `Countdown { secs }` | drains, pulses in the last 10 %, 3 flashes, then ends |
| Mirror Lights | `Mirror { colour, level }` | whole bar in the light's colour |
| Status Pixel (Offline) | `Offline` | last pixel pulsing amber |
| Compare | `Compare { left, right, split }` | two colours, no gap |
| Air Alert | `Alert` | red pulse |
| Boot / Setup / Test | `Boot { done, total }` / `Setup` / `Test` | |

The mockups are still frames, so the motion, timing and colours of Point Room, Compare,
Fan Speed, Sunrise, Wind-down, Countdown and Mirror Lights are guesses. Check them with
the designer.

## Two ways to drive the bar

### 1. Through the display: states that also change the screen

Unread, Thinking, Confirm/Action, Offline, Rooms and Air Alert. Write the data into the
display's inputs in `display.rs` (the same way the sensor block and clock go in today, with
`inputs.write(vp, &words, now)`). The director then switches the screen **and** the bar, so
they can't disagree. The slots already exist in
[`companion-ui/src/vp_map.rs`](../dwin-fw/firmware/companion-ui/src/vp_map.rs) and are
documented in [`docs/interfaces/display-vp-map.md`](../../docs/interfaces/display-vp-map.md):

| Data | Slot | What the display does |
|---|---|---|
| Hub link | `HUB` 0x1011: 0 connecting, 1 online, 2 offline | offline card + status pixel |
| Wi-Fi | `WIFI` 0x1010: 0 / 1 | Wi-Fi icon |
| AI message | `MESSAGE_TS` 0x10fe (u32 Unix s) + `MESSAGE_TEXT` 0x1100 (256 words) | AI section; a **changed** text starts Unread for 2 min and clears Thinking |
| Thinking | `THINKING` 0x1200 (32 words; any text = on) | thinking line + comet |
| Action | toast slots from 0x1300 | toast + Confirm sweep |
| Alert | alert slots from 0x1400 | Air Alert screen + red pulse |
| Other rooms | room slots from 0x1500 | Rooms screen + segments |

Text slots hold UTF-8, two bytes per word, high byte first, ending at the first zero byte.
Write the whole slot (zero-padded) so a shorter text doesn't keep the tail of a longer one.

### 2. With `light_bar::show`: bar-only states

Fan Speed, Countdown, Mirror Lights, Sunrise, Wind-down, Point Room, Compare and Air Color.

```rust
use intelli_things::light_bar::{self, Pattern};

light_bar::show(Pattern::FanSpeed(0.4), None);              // stays until cleared
light_bar::show(Pattern::Countdown { secs: 600 }, None);    // ends by itself after the flashes
light_bar::show(Pattern::Mirror { colour: light_bar::WARM, level: 0.7 }, None);
light_bar::clear_if(&Pattern::FanSpeed(0.0));               // fan off: clears only a fan speed
```

How `show` behaves:

- **One state at a time.** A new `show` replaces the last one. `clear()` removes whatever
  is shown; `clear_if(kind)` only removes that kind, so stopping the fan can't end a timer.
- **Repeats are safe.** The identical pattern again changes nothing, so a retained message
  delivered again after a reconnect doesn't restart a sunrise or a timer. A new setting for
  the same kind (e.g. fan level) updates without restarting, except timed patterns
  (Sunrise, Wind-down, Countdown, Confirm, Greeting), which start over.
- **Resume a timer with the seconds remaining**, e.g. `Countdown { secs: remaining }`.
- **Play-once patterns end by themselves:** Countdown, Confirm, Greeting. Sunrise and
  Wind-down hold their last frame until cleared. Pass a `duration` to end anything else.
- **Air Alert, Boot and Setup always show through.** The `show` state comes back after them.
  Night doesn't override it, because Sunrise and Wind-down run during night hours.

## Demo mode

`cargo run --release --features demo` builds firmware that skips the sensors and listens on
`intellithings/demo/living_room` instead (`demo_task` in [`src/mqtt.rs`](src/mqtt.rs)).
Each message is a whole room snapshot; [`publish_demo.py`](publish_demo.py) sends one.
`mqtt.rs` only parses it into `Readings`, stores it (`readings::publish`) and calls
`display::update()`; everything below reads that snapshot. What the light bar does with it:

| Snapshot field | Light bar | Path |
|---|---|---|
| air fields (`co2_ppm`, `temperature_c`, ...) | Air Color when all good, else Level Meter | display → director |
| `text` (changed) | Unread for 2 min | display → director |
| `presence` | off after 10 min away, Greeting on return | display → director |
| `fan_on` | Fan Speed at a fixed 60 % (no speed in the snapshot) | `display::update()` → `light_bar::show_devices` |
| `light_on` | Mirror Lights, warm at 60 % (no colour or level in the snapshot) | `display::update()` → `light_bar::show_devices` |

The fan wins when both are on. While either is on, it hides the air-quality pattern
underneath; when both are off (or missing) the display's pattern comes back. `washer_on`
and `dryer_on` are sent but not shown (`Readings` has no field for them).

`fan_on` / `light_on` are ordinary `Readings` fields, so this isn't demo-only: anything that
puts them in the snapshot (e.g. a future hub message) drives the bar the same way. The
normal sensor pass leaves them `None`, which counts as off.

```bash
python publish_demo.py --json room.json   # e.g. {"co2_ppm":1500,"fan_on":true,"presence":true}
python publish_demo.py --text "Opening a window would help"
python publish_demo.py --light-bar-demo                  # about 72 seconds
python publish_demo.py --light-bar-demo --step-seconds 5 # shorter steps
python publish_demo.py --light-bar-demo --dry-run        # preview without MQTT
```

The light bar sequence sends good air, three CO₂ meter levels, Fan Speed, Mirror Lights,
Thinking and Unread, then clears the summary, Thinking and device states. It uses the
existing demo, inference-status and room-summary topics; messages are not retained.
Ctrl+C also attempts to clear those states. Run against firmware built with `--features demo`.
The sequence sets presence true and turns devices off for the Home patterns. Night mode
(22:30–06:30 on the device's clock) still takes priority over air glow, meters, Thinking and
Unread. Greeting, Boot, Setup and Alert can also temporarily hide them. Avoid running the
AI publisher at the same time because it uses the same status and summary topics.
Sunrise, wind-down, countdown and compare still require firmware-side triggers; this
script only exercises the patterns already reachable over MQTT.

## What the hub sends today

From [`ai/agent/integrations/mqtt.py`](../../ai/agent/integrations/mqtt.py). All QoS 1 and
**retained**:

| Topic | Payload |
|---|---|
| `intellithings/<node_id>/display` | `{"text":"…","ts":"<ISO 8601>"}`, room message, ≤ 60 chars |
| `intellithings/ai/inference_status` | `{"state":"start thinking" \| "stop thinking","ts":"…"}` |
| `intellithings/ai/summary` | `{"text":"…","ts":"…"}`, overall, ≤ 255 chars |
| `intellithings/ai/rooms/<room>/summary` | `{"text":"…","ts":"…"}`, per room, text only |

**Unread** (room summary → `display::set_summary`) and **Thinking** (`inference_status` →
`display::set_thinking`) are wired; **Offline** could be from what's here. Nothing is published yet for actions
(Confirm), alerts, other rooms' air state (Rooms, Point Room, Compare), fan speed, light
colour (Mirror), timers (Countdown) or wake/bed times (Sunrise, Wind-down). Each needs a
topic added to `mqtt.md` first; changes there need review from the Software and AI leads.

The node **publishes** `…/sensors` and **subscribes** to
`intellithings/ai/rooms/living_room/summary` and `intellithings/ai/inference_status`, each
in its own task with its own connection ([`src/mqtt.rs`](src/mqtt.rs)). It doesn't send the `…/status` online/offline that `mqtt.md`
requires.

## Things to watch out for

- **Node ID mismatch (blocker).** Real nodes use their MAC with colons (`AA:BB:CC:…`) in
  topics. The AI pipeline's [`ai/config/display_nodes.json`](../../ai/config/display_nodes.json)
  only accepts IDs made of `A–Z a–z 0–9 _ -`, so it can't send to a real node until one side
  changes. Agree on the format with the AI side before anything else.
- **rust-mqtt 0.6 cancel safety.** `poll()` is not cancel-safe; `poll_header()` is. To publish
  sensors and receive in one loop, `select` a timer against `poll_header()`, then call
  `poll_body(header)`. The current loop waits for each PUBACK before doing anything else, so
  it wouldn't read incoming messages in the meantime.
- **The client's generics** (`Client<…, 1, 1, 1, 0, 1, 0, 0>`) allow one subscribe in
  flight: subscribe to each topic in turn and wait for its SUBACK.
- **Retained messages arrive on every (re)connect.** Fine for the display (same text doesn't
  re-trigger Unread) and for `show` (identical repeats are ignored). After a reboot, the last
  message does count as new, so Unread plays for 2 min.
- **Stuck thinking flag.** If the pipeline crashes mid-run, `inference_status` stays
  "start thinking", and the node keeps showing Thinking (not handled yet). Ignore a start
  with an old `ts` and time the flag out locally (~5 min).
- **Status and Last Will.** `mqtt.md` wants a retained `online` on `…/status` and `offline`
  as the Last Will. Set a non-zero keep-alive (e.g. 30 s), or the broker never notices a
  node that lost power.
- **Escaped JSON.** AI text can contain `\"`, `\n` or `\u` escapes. With `serde-json-core`
  use `from_slice_escaped` and an unescape buffer, or messages with them fail to parse.

## Open decisions

- **Room order** for `Rooms` and `PointRoom` slots: nothing defines it yet.
- **Air Color for bad air:** the director shows the Level Meter whenever air isn't good.
  Using Air Color there instead is a design choice.
- **Test:** the mockup shows a colour spectrum; the code shows red/green/blue/white bars
  (more useful for checking wiring).
- **Night Light:** the mockup glows along most of the bar; the code lights the middle third.
- **What the bar is for overall** is still listed as a team decision in
  [`docs/Project_Guideline.md`](../../docs/Project_Guideline.md) §3.5. What's built is
  option D, a mix.

## Hardware notes

- Data on **GPIO10** through a 3.3 → 5 V level shifter to the strip's DIN; shared GND;
  5 V for the strip straight from the supply.
- Strip length is `NUM_LEDS` in `src/led.rs` (26). Each pixel costs 96 bytes of RAM and
  ~30 µs per frame with interrupts off.
- Brightness cap `BRIGHTNESS_CAP` in `src/light_bar.rs` (0.35); the demo log prints each
  state's estimated current.
- Frames are sent with interrupts off on purpose: the async RMT send refilled its buffer too
  late and the strip stayed dark (details in `src/led.rs`).
- Strip dark? Flash `led_strip_test` first. If that's dark too, it's wiring or power.
