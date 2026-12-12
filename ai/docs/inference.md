# Home inference: DeepSeek via OpenRouter, optional Purdue primary

`ai/main.py` collects fresh Home Assistant context, then sends `context` and
`fetched_at` to the configured provider. The live deployment uses
`deepseek/deepseek-v4.1-flash-1017` through OpenRouter (`GENAI_ENABLED=0`).
When enabled, Purdue GenAI Studio is tried first with OpenRouter fallback on model errors. It does not send the duplicate raw MCP envelope.
This stage can execute up to eight distinct targeted actions per cycle, then save a structured
recommendation. With `DEMO_INTENTS_ENABLED=1`, it records a requested demo state
without changing observed devices; otherwise it uses the configured
`intent__HassTurnOn` MCP control.

Code entry points: [`agent/pipeline.py`](../agent/pipeline.py) coordinates stages
and saves the inference result; [`agent/inference.py`](../agent/inference.py)
handles model/tool interaction and returns validated summaries;
[`agent/publishing.py`](../agent/publishing.py) records output delivery;
[`agent/storage.py`](../agent/storage.py) provides timestamps and atomic writes.

## Configuration

Complete [local pipeline setup](../README.md#current-local-python-pipeline) first.
The primary provider uses `GENAI_API_KEY` and `GENAI_MODEL` (default
`gpt-oss:120b`) from the root `.env`. The fallback uses `OPENROUTER_MODEL`
and `OPENROUTER_API_KEY`. Leave `GENAI_API_KEY` blank to use OpenRouter only.
All commands below run from the repository root.

Purdue's [hosted model documentation](https://docs.rcac.purdue.edu/services/genai/models/)
recommends GPT-OSS 120B for general reasoning and documents automatic tool calling.
It fits this text-only sensor interpretation and restricted control workflow.
Purdue also lists Qwen for coding/agentic workflows and Gemma/Llama for image
inputs. This choice is based on documented capabilities, not a smart-home
benchmark. Confirm account-specific access through `GET /api/models` and test
latency with a synthetic snapshot before deployment.

The [Purdue API](https://docs.rcac.purdue.edu/services/genai/api/) uses Bearer
authentication at `https://genai.rcac.purdue.edu/api/chat/completions`.
The adapter targets vLLM models using `response_format` JSON schema; Ollama
models require a different `format` payload and are not supported by this adapter.

Exported environment variables take precedence. Edit
[`../prompts/home_status.txt`](../prompts/home_status.txt) to change the system
prompt. It is loaded on every cycle, independently of the working directory.

```bash
.venv/bin/python ai/main.py
# Collect without an LLM request:
.venv/bin/python ai/main.py --collect-only
# Optional overrides:
.venv/bin/python ai/main.py --prompt-file ai/prompts/home_status.txt --llm-timeout 45 --max-tokens 2048
```

## Outputs and failures

The output directory defaults to `~/.local/state/intellithings/mcp/` and can be
changed with `--output-dir`:

| File | Meaning |
|---|---|
| `latest.json` | Last successful context snapshot, observation time, and raw MCP result |
| `status.json` | Latest collection success or failure |
| `inference.json` | Last successful model response, parsed recommendation, actions, timestamps, and usage |
| `inference_status.json` | Latest inference success, failure, or skip reason |
| `actuators.json` | Generated discovery inventory and `llm_tools`; not the static allowlist |
| `actions.json` | Latest discovery/execution cycle's action records; not permanent history |
| `dashboard_status.json` | Dashboard publication success, failure, or skip reason |
| `mqtt_status.json` | Per-topic MQTT publication results, truncation, or skip reason |
| `thinking_status.json` | Start/stop thinking publication results; startup reset until inference begins |

Writes are atomic and owner-only. Collection failure skips inference; the pipeline
passes the newly collected snapshot directly to inference rather than rereading
an old file. Inference failure preserves both the sensor snapshot and previous
successful inference, and returns a nonzero exit code. Check inference status and
`input_fetched_at` before displaying a saved response as current.

Requests use low reasoning effort, a 45-second total inference deadline, and a
2048-token per-request completion cap (including reasoning tokens).
After MCP discovery, Purdue receives the remaining inference time less a fallback
reserve of ten seconds (half the remainder for budgets under twenty seconds). That deadline covers both its initial and post-tool
requests; time spent executing a tool also consumes the budget. OpenRouter uses
the remaining overall budget. Increasing `--llm-timeout` also increases the Purdue budget. The systemd unit allows 120 seconds for collection, inference,
and parallel dashboard/MQTT publication; reinstall the unit and reload systemd after updating an existing setup.

HTTP/connection errors, timeouts, empty or truncated responses, invalid JSON,
schema failures and invalid proposed tool calls switch the cycle to OpenRouter.
Once switched, all subsequent model requests in that cycle use OpenRouter.
There are no same-provider retries. Both-provider failure preserves the last
successful inference and skips summary publication. Cancellation propagates.
Collection, MCP execution and local persistence failures do not retry the
pipeline. In particular, an uncertain actuator timeout is journaled and never
retried. If a completed action's follow-up model request fails, OpenRouter receives
the existing conversation and tool result with further tool calls disabled.

Install `ai/requirements.txt`; PyYAML parses the HA context inventory.

Room discovery uses HA `areas`, not substrings of device names: Bedroom and Second
Bedroom remain distinct. Entities with no area are still included in the overall
context. The saved snapshot preserves all readings. In demo intent mode, model input
omits unavailable legacy sensors in areas with usable demo observations; usable
readings are also grouped by room. The prompt distinguishes missing data and
requested settings from observed conditions. The collector uses Assist-exposed MCP context, not every entity in the
HA REST API. New sensors must be exposed to Assist and assigned to an HA area to
receive a room-specific assessment. No HA exposure settings are changed by discovery.
Area names that normalize to the same key fail the cycle rather than mixing rooms.
Renaming/removing an HA area does not delete its old retained MQTT summary; consumers
must use `ts` to check freshness. Publishing topics does not create HA sensor entities
or dashboard cards automatically.

## Structured recommendations and Python loader

The prompt requests JSON, and the API request enforces the JSON Schema generated
from `ai/agent/response.py`. The pipeline validates the response before saving it.
`inference.json` now has envelope `schema_version: 6`, retains the original JSON
string in `content`, and exposes its parsed fields in `recommendation`:

- `summary`: short overview, at most 255 characters.
- `room_summaries`: one required string for every area in the fresh HA context,
  plus any configured display destinations. Keys are normalized HA area names
  (for example `Second Bedroom` → `second_bedroom`), each nonempty and at most
  130 characters. The response schema is rebuilt each cycle and rejects missing
  or invented room keys. `room_inventory` in the saved envelope records names
  and entity counts for auditing coverage. The prompt targets 1–3 short sentences per room and
  uses "Sensor data unavailable" when that room has no usable readings. Messages
  interpret the available room sensors: highlight an issue and a useful suggestion,
  or give a reassuring assessment when supported. They should not list raw readings
  or automatically lead with temperature.

The model returns only these two fields. Relevant missing data, unavailable
controls, and failed tool calls are described briefly in the summaries. Executed
calls are recorded separately by the pipeline in `actions`, alongside timestamps
and request usage. Invalid JSON, extra or missing fields,
or incorrect field types trigger fallback; if the fallback also fails,
inference fails and preserves the last valid file.
The envelope's `provider` and `requested_model` identify the final responder.
`requests` records each attempt's provider, requested model, available response ID
and usage, and failure category (without API error bodies or credentials).
The final response's usage remains separate from the per-attempt usage.
Older responses with `changes`/`missing_information` or without `room_summaries`
cannot be loaded with the updated structured loader; run a new cycle.
All summaries share a single final model
response; the existing optional tool-call round trip is unchanged.

Print the extracted fields from a saved response:

```bash
.venv/bin/python ai/agent/response.py ~/.local/state/intellithings/mcp/inference.json
```

From Python with `ai/` on the import path:

```python
from agent.response import load_response

recommendation = load_response('/home/intellithings/.local/state/intellithings/mcp/inference.json')
print(recommendation.summary)
for room, summary in recommendation.room_summaries.items():
    print(room, summary)
```

The loader validates saved content; callers should still check
`inference_status.json` and `input_fetched_at` for freshness.

## MCP actuator control

Each cycle discovers MCP tools and matches the fresh GetLiveContext inventory
against [`allowed_actuators.json`](../config/allowed_actuators.json). This is the static
allowlist, distinct from runtime `actuators.json`. Only configured, uniquely named entities visible
in MCP context with on/off state can be targeted. The initial target is the
virtual `input_boolean.cooling_actuator` named **Turn Cooling On**. It is exposed
to Assist on the project HA instance. It is a flag, not a temperature setpoint;
no physical heating/cooling behavior is assumed.

To add a virtual actuator, expose it in HA under Settings → Voice assistants →
Expose, add its exact friendly name, domain, and purpose to the configuration,
and inspect runtime `actuators.json` after the next cycle. Missing entities are
reported there and sent to the LLM as missing rather than silently controllable.
If HA changes the context format, unrecognized entities are not offered as targets.

The model receives a narrowed `intent__HassTurnOn` schema with exact names and
domains. Broad area calls and other tools are rejected. A batch of up to eight calls is validated before any action, then executed sequentially.
Duplicate targets and call IDs are rejected. Every result is sent back to the model, and a second request generates the final
JSON with tools disabled. The same total `--llm-timeout` budget covers discovery,
model requests, and all tool calls. There are no action retries.

`actions.json` records the call before execution and its result afterward, even
if the final model response fails. Discovery resets this file each cycle, so it
is not a historical action log. A pending/unknown result does not prove the
action failed; check HA before retrying. `inference.json` includes actions and
per-request token usage. Its top-level usage is only the final model request.
Manual and timer cycles sharing an output directory cannot overlap.

HassTurnOn cannot edit `input_text` messages, set thermostat targets, or change
sensor readings. Those require separate supported controls. The overall AI summary
helper is updated automatically after successful inference, independently of LLM
tool calls; room summary helpers are not updated. Exposing devices is a
configuration operation, not an MCP control action.

## Dashboard summary

Every successful inference publishes `recommendation.summary` verbatim to
`input_text.ai_summary_overall` using HA's `input_text.set_value` service over
REST, then reads the helper to verify the value. The prompt and response schema
limit summary to 255 characters. Existing responses with longer summaries must
be regenerated before using the updated loader.

The pipeline uses `HA_BASE_URL` and `HA_LONG_LIVED_TOKEN` for this step, with a
10-second deadline. `dashboard_status.json` records publication success, failure,
or a skipped cycle. Collection-only and failed inference runs leave the previous
helper text intact. A dashboard failure returns a nonzero exit code while keeping
the successful inference and its status. The existing 120-second service budget
covers collection (60), inference including start status (45), parallel
dashboard/MQTT publication (10), and stop status (2).

This is an automatic publication step, not an additional LLM tool. Runtime
`actuators.json` includes `llm_tools`, the exact callable definitions supplied to
the model providers, alongside `advertised_tools`, the wider MCP server tool list.

## MQTT display summaries

After successful inference, the pipeline publishes `recommendation.summary` to
`intellithings/ai/summary`. Every discovered room also gets a retained summary at
`intellithings/ai/rooms/<room_key>/summary`, for example
`intellithings/ai/rooms/second_bedroom/summary`. Subscribe to
`intellithings/ai/rooms/+/summary` to receive all rooms. These publications use the
same `{ "text": "...", "ts": "..." }` payload as display messages.

Optional copies go to physical/emulated displays using the node-to-room mapping
in [`display_nodes.json`](../config/display_nodes.json).
This mapping is independent of Assist exposure and the actuator allowlist. The
default display topics match the ESP32 emulator's existing subscriptions:

```text
intellithings/emu-kitchen/display
intellithings/emu-bedroom/display
intellithings/emu-living-room/display
```

Each payload is JSON with the appropriate summary in `text` and the same `ts`
from `inference.json`'s `generated_at`, for example a kitchen display message:

```json
{"text":"Warm; ventilation recommended","ts":"2026-10-18T12:00:00+00:00"}
```

Publication calls HA's REST `mqtt.publish` service using `HA_BASE_URL` and
`HA_LONG_LIVED_TOKEN`. HA must have a working MQTT integration connected to the
emulator's broker. No additional Python dependency, broker credentials, Assist
exposure, or model request is required. QoS is 1 and messages are retained, so
subscribing devices receive the latest summary after reconnecting. Retained
summaries have no automatic expiry; use `ts` to judge freshness.

The emulator accepts at most 400 UTF-8 bytes of text and a 512-byte JSON payload.
Device payloads respect these limits, shortening text with an ellipsis if needed
and accounting for Unicode and JSON escaping. The overall MQTT summary is sent
verbatim, as is the dashboard helper. `mqtt_status.json` records the generation
timestamp and each topic's `truncated`, `payload_bytes`, and `ok`/`error`.
Success means HA accepted the publish service call;
it is not confirmation that a device displayed the message.

Dashboard and MQTT publication run independently and concurrently, with bounded
requests. All configured topics are attempted even if one fails. A publication
failure returns a nonzero pipeline exit code without discarding successful
inference or preventing the other output. Collection-only, collection failure,
and inference failure skip summary publication and leave retained summaries unchanged. The next
successful cycle publishes a fresh summary; there are no application retries.

To add or remove destinations, edit `display_nodes.json`; the next cycle reads it.
The file maps node IDs to any room key (lowercase letters, digits, underscores),
for example `"demo-second-bedroom": "second_bedroom"`. Use `{}` to disable
device copies while still publishing all discovered room summaries, the overall
summary, and status. A configured room absent from HA context remains in the
inventory with zero entities and should receive "Sensor data unavailable".
Removing a destination does not clear its previously retained message.

Run `.venv/bin/python ai/main.py`, then inspect
`~/.local/state/intellithings/mcp/mqtt_status.json`. On the emulator, check
**AI messages** at `http://intellithings-emu.local/` (or its LAN IP), the
`/api/messages` endpoint, or the `[AI MESSAGE]` serial output. Compare both text
and timestamp with the saved inference. Reconnecting a display subscriber should
deliver the retained message without another model run.

## Shared thinking status

The pipeline publishes retained JSON to `intellithings/ai/inference_status`:
`{"state":"start thinking","ts":"<ISO8601>"}` before inference and
`{"state":"stop thinking","ts":"<ISO8601>"}` after inference and output
publication. Python controls this state; it never requires a model request.
The final reset also runs on validation errors, model timeouts, publication
failures, and normal task cancellation. Each status request has a 2-second bound.

At the start of each full cycle, a stop/reset is sent concurrently with context
collection to recover a stale retained flag from a previous interrupted run.
`--collect-only` sends no MQTT messages. `thinking_status.json` records the
startup reset until inference starts, then the start/stop results for that
inference. Status failures do not prevent generation or summary delivery, but
a failed start or stop publication makes the cycle return a nonzero exit code.

Stop means the pipeline is no longer thinking, not that the inference succeeded;
check `inference_status.json` and summary timestamps for success/freshness.
A hard process kill or unreachable broker can leave an old flag until the next
successful reset; use the status timestamp to detect that case. All HA cards
can read `sensor.ai_inference_status`. Emulator firmware needs an additional
subscription to render the shared status; its room message subscriptions already work.

`request_status.json` records provider attempts, elapsed seconds, and sanitized
failure categories even when inference fails. It contains no API credentials.

Set `GENAI_ENABLED=0` for OpenRouter-only routing while preserving the Purdue key.
Set it to `1` to restore Purdue-first routing with fallback.


## Demo master v1.4 context and timing

The 55 additions in `config/demo_v1_4_fields.json` are registered as read-only HA
observations by `tools/register_demo_observations.py --publish`, assigned to their
room areas and exposed to Assist. Outside/home observations remain household
context; indoor room measurements are not replaced by outdoor temperature.
The watcher stores outdoor values with their metric units and current demo state.
Inference receives this as `outdoor_context` only when that state still matches.
Smoke, CO, leaks, alarms and outages take precedence over comfort suggestions.
Weather observations are simulated, not a forecast; no previous scenario is reused.

MQTT update events already trigger assessments after a two-second debounce. Demo
cycles now have a 12-second work budget with a bounded final thinking reset, and
`cycle_status.json` records elapsed time and success. Slow requests are cancelled;
uncertain actions remain journaled and are not retried. This targets the minimum
16-second scenario interval; timeouts can still prevent a new summary being published.
Normal non-demo scheduled cycles retain their existing budgets.


## Action presentation

The prompt favors proactive, evidence-backed improvements across rooms, using
up to eight distinct tools per batch. Output describes confirmed HA target
settings without demo/request terminology. Observations remain distinct from
control targets: intent helpers do not mutate the demo master or prove a physical
change. Do not increase random sampling to produce arbitrary actions.
DeepSeek reasoning is disabled to fit the short interactive cycle budget.
Both providers omit structured-summary formatting during tool selection, then
require the summary schema after tool results. This lets DeepSeek emit actual
function calls instead of fitting action descriptions into summary JSON.


### Unchanged and repeated targets

The demo tool inventory includes the observed value separately from the HA target
helper. Execution compares the current snapshot value before any HA write:
matching booleans, enum states and numeric values return `skipped_no_change`.
A control already acted on in that snapshot returns `skipped_duplicate`, even if
the model proposes a different target. Neither result creates a new action card.
A historical helper value from another snapshot does not block a justified new
change after the demo generates a fresh observed state.

### Demo prompt interpretation

`home_status.txt` supplies the shared evidence, tool-result and display contracts.
`demo_mode.txt` is appended only for a current demo snapshot or an intent-only
control inventory. It supplies configured demo danger thresholds, hazard priority,
weather/occupancy interpretation and urgent wording. The current eight-control
batch support and hard 130-character room limit supersede the older guide's
one-control and 60-character assumptions. Short urgent messages remain encouraged.
The story clock is used only when supplied; collection timestamps never stand in
for it. No scenario title or expected-response metadata is added as model evidence.

Action calls now require `reason`: a brief public explanation of the observed condition and intended benefit (1–130 characters, nonblank, single line). Validation occurs before any HA write. The reason is recorded with the successful target and published in history and current spotlight attributes. It is never passed as a device service parameter. Skipped, failed and superseded actions do not create successful-action reasons. Whole-home MQTT summaries also carry `display_time_et`, formatted using America/New_York rules for the timestamp. The summary timestamp sensor exposes only the short time and EST/EDT suffix for consumers that display it; Zircon no longer duplicates the whole-home summary.
