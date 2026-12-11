# Home Assistant config

Home Assistant summary entities and dashboard setup for the local agent.
The legacy sensor discovery script is [`register_emulator.py`](register_emulator.py);
see its [setup instructions](../mosquitto/README.md#emulator-readings-in-home-assistant).
Secrets stay outside version control. See [the AI README](../../README.md).

## Demo requested-state controls (intent only)

`ai/tools/register_demo_intents.py --publish` registers 43 MQTT switch/select/number
helpers named **Requested …**, exposes them to Assist, and writes the typed tool
allowlist to `ai/config/demo_intents.json`. The controls cover appliance states,
AC modes/targets, humidifier targets, blinds, and door/window requests. Occupancy,
motion and car location remain observations. Limits and options come from the
demo master's inventory. Requested helpers have distinct entity IDs beginning
`intellithings_requested_`; existing `intellithings_demo_` sensors remain unchanged.

With `DEMO_INTENTS_ENABLED=1` in the root `.env`, the agent advertises only
`request_demo_device_change`, replacing the legacy cooling-helper tool. It records
up to eight distinct requests per cycle through HA's switch/select/number services, verifies
the requested helper state, journals `intent_recorded`, and publishes a combined
room request display message. It never calls a service on an observed/physical entity.
The tool validates the exact allowlisted target, type, options and numeric limits.

The request topics `intellithings/demo/requests/<room>/<field>` are retained at
QoS 1. The demo master does not subscribe to them. HA service success and helper
confirmation mean **intent recorded**, not that a device changed. Helper values persist until changed again. With the demo watcher enabled, active
request indicators belong only to the current snapshot and clear on the next
scenario. The Home AI panel reports whether that snapshot is awaiting assessment,
being assessed, or completed with/without a request. To return to the legacy tool, remove the environment flag;
to disable autonomous runs, stop both `intellithings-context.timer` and
`intellithings-demo-watch.service`, and allow any in-flight run to finish.

The setup script also registers room overview and labeled device-display sensors,
using the original demo MQTT payloads. Do not expose these presentation-only or
AI-generated sensors as observation inputs.

## Expose all demo inputs to the AI

The pipeline collects `homeassistant__GetLiveContext`, which only includes entities
exposed to Assist. Being visible in HA or on the demo panel does not imply exposure.
HA's default sensor-class rules omit occupancy, illuminance, distance, PM1 and
unclassified sensors/binary sensors (including demo appliance states and VOC index).

Under **Settings → Voice assistants → Expose**, explicitly expose every entity whose
ID starts with `sensor.intellithings_demo_` or `binary_sensor.intellithings_demo_`
to Assist. Repeat this for newly added demo entities. Do not expose generated AI
summary sensors as inputs. On December 6, 2026, all 126 current demo input entities
were explicitly exposed through HA's supported `homeassistant/expose_entity`
WebSocket command (`assistants: ["conversation"]`, `should_expose: true`). HA persists
these per-entity settings; the pipeline needs no alternate ingestion path.

Verify coverage in `~/.local/state/intellithings/mcp/latest.json`, then check that
`inference_status.json` reports success with the same `input_fetched_at` timestamp.
The complete context is saved in the snapshot. In intent-only demo mode, unavailable
legacy IntelliThings sensors are omitted from the model input when the same HA area
has usable demo readings; usable observations are also grouped by area to avoid
confusing the two sensor sets. Values use HA's reported units
(e.g. Fahrenheit and inches on the current instance), which accompany the states.

## Room summaries and overall inference status

These MQTT sensors are registered in the project HA instance. They use the
message's `text` field as state (or `state` for inference status), with `ts` as
a timestamp attribute. MQTT discovery must remain enabled.

| Entity | Message topic |
|---|---|
| `sensor.kitchen_ai_summary` | `intellithings/emu-kitchen/display` |
| `sensor.bedroom_ai_summary` | `intellithings/emu-bedroom/display` |
| `sensor.living_room_ai_summary` | `intellithings/emu-living-room/display` |
| `sensor.bathroom_ai_summary` | `intellithings/ai/rooms/bathroom/summary` |
| `sensor.garage_ai_summary` | `intellithings/ai/rooms/garage/summary` |
| `sensor.laundry_ai_summary` | `intellithings/ai/rooms/laundry/summary` |
| `sensor.office_ai_summary` | `intellithings/ai/rooms/office/summary` |
| `sensor.second_bedroom_ai_summary` | `intellithings/ai/rooms/second_bedroom/summary` |
| `sensor.ai_summary_overall` | `intellithings/ai/summary` |
| `sensor.ai_inference_status` | `intellithings/ai/inference_status` |

Summary messages use `{"text":"...","ts":"<ISO8601>"}`. Room
summaries target 1–2 short sentences, at most 130 characters, and are grounded in each room's
readings; missing readings should produce a message such as "Sensor data unavailable".
The overall summary keeps its existing 255-character limit. One model response
contains only the overall and room summaries. Executed tool calls are recorded
separately in the pipeline's action log; summaries mention relevant limitations
and failed actions.

The shared inference status uses
`{"state":"start thinking","ts":"<ISO8601>"}` and
`{"state":"stop thinking","ts":"<ISO8601>"}`. The pipeline, not the LLM,
sets it around inference and publication, including handled failures and startup recovery.
Stop means inference is no longer running, not that it succeeded. Timestamps let
dashboards detect a stale status after an abrupt crash or lost MQTT connection.
All summary and status topics use QoS 1 and retention. HA cards can all read the shared
status; emulator firmware would need an additional subscription to use it.

The existing `input_text.ai_summary_overall` helper continues to receive the
overall summary for older dashboard cards. New cards can use the MQTT sensors:

```yaml
type: markdown
content: |
  {% if is_state('sensor.ai_inference_status', 'start thinking') %}
  **Thinking…**
  {% endif %}
  {{ states('sensor.ai_summary_overall') }}

  **Kitchen:** {{ states('sensor.kitchen_ai_summary') }}
  **Bedroom:** {{ states('sensor.bedroom_ai_summary') }}
  **Living room:** {{ states('sensor.living_room_ai_summary') }}
  **Second bedroom:** {{ states('sensor.second_bedroom_ai_summary') }}
  **Bathroom:** {{ states('sensor.bathroom_ai_summary') }}
  **Garage:** {{ states('sensor.garage_ai_summary') }}
  **Laundry:** {{ states('sensor.laundry_ai_summary') }}
  **Office:** {{ states('sensor.office_ai_summary') }}

  {% set ts = state_attr('sensor.ai_summary_overall', 'ts') %}
  {% if ts %}
  Updated: {{ as_local(as_datetime(ts)).strftime('%d %b %Y, %H:%M') }}
  {% endif %}
```

The pipeline discovers rooms from Assist-exposed HA areas and publishes every
room to `intellithings/ai/rooms/<room_key>/summary`. Bedroom is the demo master
bedroom's HA area; Second Bedroom is a separate destination. Existing emulator
display topics continue to receive copies for their three configured rooms.

After a successful inference includes a new room, register its summary entity:

```bash
# Preview discovery configurations from the latest successful inference:
.venv/bin/python ai/deployment/home_assistant/register_summaries.py
# Register missing entities using retained MQTT discovery:
.venv/bin/python ai/deployment/home_assistant/register_summaries.py --publish
```

The script preserves existing `sensor.<room_key>_ai_summary` entities, including
the original three display subscriptions. It adds missing entities with a `ts`
attribute; retained room messages populate their states immediately. It does not
edit dashboards or expose the generated summaries to Assist. If an entity was
manually renamed, check its registry entry before rerunning to avoid another
summary entity for that room. Use `--inference-file` for a different state directory.

## Demo master v1.2 update triggers

The demo watcher subscribes to `intellithings/demo/home/updated` with QoS 1.
It accepts non-retained `home_updated` events from every source, including the
scenario loop. After a two-second settling delay and a successful current-state
HTTP refresh, it starts `intellithings-context.service`. If inference is active,
new events coalesce into one run for the newest state. The five-minute timer
remains a backup; HTTP state polling maintains indicators without triggering runs.

The last 512 event IDs and newest pending event persist in
`~/.local/state/intellithings/mcp/demo_events.json`; duplicates are ignored across
watcher restarts. Malformed/retained events are ignored. MQTT reconnects retry
after three seconds. Because update events are not retained, events sent while
the listener is disconnected may be missed; the timer provides recovery.

Install `ai/requirements.txt` (includes aiomqtt), then restart
`intellithings-demo-watch.service` after changing this listener.
