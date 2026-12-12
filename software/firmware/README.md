# Firmware

For the **light bar** (states, animations, and how to drive them from MQTT), see
[`LIGHT_BAR.md`](LIGHT_BAR.md).

For the standalone **C LED strip test** on GPIO10, see
[`led_strip_test_c/README.md`](led_strip_test_c/README.md) for ESP-IDF setup,
compile, and flash commands.

Bare-metal **`no_std` Rust firmware for the ESP32-C6**, using `esp-hal`, `esp-rtos`,
Embassy async tasks/networking, and `esp-radio` for Wi-Fi. The package and binary are
named `intelli_things`.

## Toolchain and setup

Install [rustup](https://rust-lang.org/tools/install/). The checked-in
`rust-toolchain.toml` selects **stable Rust**, the `rust-src` component, and the
`riscv32imac-unknown-none-elf` target. `Cargo.toml` requires Rust **1.95 or newer**
and uses edition 2024. Nightly Rust and an ESP-IDF installation are not required.
The `unstable` features enabled on ESP crates expose experimental APIs; they do
not select a nightly compiler.

From the repository root:

```bash
cd software/firmware
rustup update stable
cargo install espflash --locked
```

Create `.cargo/esp-config.toml` as described below before building; `.cargo/config.toml`
includes it for local Wi-Fi settings.

```bash
cargo build                 # build without flashing
cargo run                   # build, flash a connected ESP32-C6, and monitor serial output
cargo fmt --check
cargo clippy
```

`cargo run` uses the configured runner: `espflash flash --monitor --chip esp32c6`.

## Demo mode

The Cargo feature `demo` disables sensor startup in `main` at compile time:

```bash
cargo build --features demo # build demo firmware
cargo run --features demo   # build, flash, and monitor demo firmware
cargo build                # build normal sensor firmware
```

Demo builds skip starting the PMS5003, LD2410C, and I2C sensor tasks.
The display, network, and LED initialization still run. Instead of publishing
sensor readings, the demo MQTT task subscribes at QoS 1 to
`intellithings/demo/living_room` (the topic `publish_demo.py` publishes to) using the
configured broker and credentials. It stores the JSON `text` field in `readings::latest().text`, then
calls `display::update()` to display the shared snapshot, for example:
`intellithings/demo/living_room` using the configured broker and credentials.
Demo messages accept sensor fields using the same names as `Readings::to_json()`
(such as `temperature_c` and `humidity_pct`). Each valid demo message replaces
the shared sensor snapshot; omitted sensor fields become `None`. An optional
`text` field also updates the display summary.

## Room summaries

Both normal and demo builds subscribe at QoS 1 to
`intellithings/ai/rooms/living_room/summary` using the configured broker and
credentials. The JSON `text` field updates the display independently of sensor
readings, for example:

```json
{"text":"The living room is comfortable.","ts":"2026-12-06T12:00:00Z"}
```

Other JSON fields are ignored. Retained summaries are displayed on connection;
the task reconnects and subscribes again after failures. Invalid payloads and
missing or null `text` values are ignored. Empty text clears the summary. Long
text is truncated at a UTF-8 character boundary to the display's 512-byte message
capacity. The subscriber accepts MQTT packets up to 2048 bytes.

## Inference status

Both normal and demo builds also subscribe at QoS 1 to
`intellithings/ai/inference_status`. A payload of `{"state":"start thinking"}`
calls `display::set_thinking(true)`, which writes "Thinking…" to the display's
`THINKING` input: Home shows a thinking line and the light bar plays Thinking.
`{"state":"stop thinking"}` clears it, and so does a new summary. Invalid JSON, missing states, and unknown states are ignored.
The task keeps listening and reconnects after failures.

The light bar follows the snapshot too: air quality, a new `text` (Unread) and
`presence` go through the display, and `fan_on` / `light_on` show Fan Speed / Mirror
Lights (the fan wins when both are on; a missing field counts as off). See
[`LIGHT_BAR.md`](LIGHT_BAR.md#demo-mode).

## Current implementation

- `src/bin/main.rs`: hardware, heap, and RTOS initialization; async entry point.
- `src/lib.rs`: library module exports.
- `src/wifi.rs`: Wi-Fi connection, DHCP, Embassy network runner, and ping smoke test.

Wi-Fi setup returns the controller and network stack. Keep the controller alive to
maintain the connection, and reuse the stack for subsequent network operations.

Current bring-up: boot → Wi-Fi → DHCP → ping. MQTT and sensor snapshots are planned
next steps, not implemented yet.

[`Firmware_Architecture.md`](../Firmware_Architecture.md) describes the earlier
ESP-IDF design; its toolchain and threading instructions do not match this firmware.

## Wi-Fi and ping smoke test

Credentials are supplied through the local, ignored
`.cargo/esp-config.toml`; they are embedded into the firmware at build time. Do not
commit that file or share firmware images containing real credentials.

```toml
[env]
WIFI_SSID = { value = "your-2.4GHz-network", force = true }
WIFI_PASSWORD = { value = "your-password", force = true }
```

The firmware connects with DHCP and sends one ICMP echo request to `8.8.8.8`,
with a three-second timeout. The network stack has six socket slots for DHCP,
DNS, ping/SNTP, sensor MQTT, room-summary MQTT, and inference-status MQTT.
Increase the capacity if adding more simultaneously active
sockets.

Flash and monitor with `cargo run`; the serial output should show `Wi-Fi
connected`, `DHCP configured`, and either the round-trip time or a ping error.
