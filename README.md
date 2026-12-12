<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo/IntelliThings-logo-horizontal-white.svg">
    <img src="docs/assets/logo/IntelliThings-logo-horizontal-black.svg" alt="IntelliThings" width="480">
  </picture>
</h1>

<p align="center"><b>An LLM-powered smart home companion system — from IoT to AIoT.</b></p>

<p align="center">
  <img src="docs/assets/sensor-node-hero.jpg" alt="An IntelliThings sensor node in its 3D-printed case: the display shows the bedroom's readings and the AI's advice, with the LED bar glowing underneath" width="760">
</p>
<p align="center"><sub>The master bedroom node: live readings, and the AI's message for this room.</sub></p>

Most smart homes stop at "if this, then that" rules that someone has to write by hand.
IntelliThings closes the loop: sensor nodes in each room report what's going on, an LLM agent
reasons over the whole home, and Home Assistant carries out its decision. The node's display
then tells you what happened and why.

*Example:* the bedroom is 82 °F and someone is in it. The agent decides to cool the room,
Home Assistant turns on the fan, and the bedroom display reads "Room was 82 °F, turned on the
fan."

No cameras or microphones: the nodes only measure the environment. Everything between the
devices runs on open protocols (MQTT, Home Assistant, MCP).

## How it works

```
Sensor nodes (ESP32-C6) in the kitchen, bedroom and living room
        │  MQTT: sensor readings              ▲  MQTT: the AI's message for that room
        ▼                                     │
Raspberry Pi 5
  Mosquitto broker → Home Assistant (entities, virtual devices, dashboard)
  Python agent, every 5 minutes:
    reads the home through Home Assistant's MCP server
    → asks Purdue GenAI Studio first, with OpenRouter fallback
    → runs at most one allowed action
    → publishes room messages and a summary for the displays and the dashboard
```

Purdue is used when `GENAI_API_KEY` is configured; otherwise the pipeline uses
OpenRouter only. See [AI setup](ai/README.md) for provider configuration.

The agent decides and Home Assistant acts. Actions go to real devices where we have them
and to Home Assistant virtual devices (thermostat, lights, fan, purifier, humidifier) for
the rest.

## The sensor node

| Block | Part |
|---|---|
| MCU | ESP32-C6-DevKitC-1, on sockets on a custom PCB |
| Air and light | SHT41 (temperature, humidity) · SGP40 (VOC) · SCD41 (CO₂) · PMS5003 (PM1.0/2.5/10) · BH1750 (light) |
| Presence | LD2410C mmWave radar · VL53L0X time-of-flight distance |
| Display | DWIN 5" 800×480 screen |
| Light bar | WS2812B addressable LEDs |
| Power | USB-C 5 V, boosted to 12 V for the display |

The firmware is bare-metal `no_std` Rust (esp-hal + Embassy). The build went in three
stages: an emulator ESP32 that simulates three nodes so the AI work could start early, two
identical breadboard rigs, and three final nodes on custom PCBs in 3D-printed enclosures.

## Demo mode

At the ECE SPARK booth the room won't change, so real sensors would give the AI nothing to
react to. A demo master (an ESP32-C3 with a game buzzer) feeds Home Assistant a simulated
nine-room home instead. Hit the buzzer and it rolls a new house, anything from cooking
breakfast to burnt toast, and you can watch the AI respond. In the current demo, AI actions record requested
settings in Home Assistant; they do not change the demo master or physical devices.
The [Live dashboard](ai/deployment/dashboard/README.md) embeds a
[Zircon floorplan](ai/docs/3d-floorplan-plan.md) with room heatmaps and current
request indicators. See [`demo/`](demo/README.md).

## Repository

| Path | What's in it |
|---|---|
| [`hardware/`](hardware/README.md) | KiCad project and libraries, enclosure CAD, parts list and design decisions |
| [`software/`](software/README.md) | Node firmware in Rust |
| [`ai/`](ai/README.md) | The Python agent, prompts, Home Assistant and broker setup, tests |
| [`ai/emulator/`](ai/emulator/README.md) | Emulator ESP32 that simulates three nodes |
| [`demo/`](demo/README.md) | Demo mode and the demo master firmware |
| [`docs/`](docs/Project_Guideline.md) | Project guideline and the shared contracts in `docs/interfaces/` (MQTT topics, display, pins) |

Built with Rust, C (ESP-IDF), Python, Home Assistant, Mosquitto, OpenRouter and KiCad.

## Team

| Subteam | Lead |
|---|---|
| Hardware | @LiamWatson-Purdue |
| Software | @LukeTuthill |
| AI | @ProgrammingJohn |
| Project managers | @spicybutter · @rakkicow |
