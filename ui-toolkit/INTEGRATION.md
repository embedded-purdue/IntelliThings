# Integrating with the existing dashboards

Paths below are relative to the repository root. This guide describes the current custom integration, not a stable upstream Zircon SDK.

## Source map

| Concern | Source |
| --- | --- |
| HA custom card, Shadow DOM styles, history and room details | `ai/deployment/dashboard/intellithings-live.js` |
| HA installer, resource versioning and dashboard backup | `ai/deployment/dashboard/install.py` |
| Zircon overlay styles | `ai/deployment/zircon/demo-cards.css` |
| Zircon independent card docks, curves, reasons, logo | `ai/deployment/zircon/demo-cards.js` |
| Idle orbit and heatmap interpolation helper | `ai/deployment/zircon/demo-orbit.js` |
| Asset installer with content hashes | `ai/tools/style_zircon_demo.py` |
| Version-checked renderer hooks, derived bundle, original backup | `ai/tools/zircon_heatmap_style.py` |
| Floorplan bindings and ceiling-light destinations | `ai/config/zircon_demo.json`, `ai/tools/map_zircon_demo.py` |
| Demo-state association and spotlight payloads | `ai/agent/demo_state.py`, `ai/tools/watch_demo.py` |
| Typed action call, validation and persisted reason | `ai/agent/demo_intents.py` |
| MQTT entity discovery | `ai/tools/register_demo_intents.py` |
| Summary publication and short ET timestamp | `ai/agent/integrations/mqtt.py` |
| Agent copy and demo interpretation | `ai/prompts/home_status.txt`, `ai/prompts/demo_mode.txt` |

## Data contracts

HA's card receives states via its `hass` setter, without frontend tokens. Zircon uses its existing authenticated state feed. A guarded renderer hook exposes current spotlight actions in `data-it-actions` on the native sensor row; the overlay reads that JSON and pairs each text with its reason. Reasons live in attributes so multi-action rooms are not squeezed into HA's 255-character state limit. Warning/expired spotlights carry no action explanations.

Example successful persisted action:

```json
{
  "state_id": "opaque-snapshot-id",
  "room": "laundry",
  "entity_id": "switch.intellithings_requested_laundry_fan_on",
  "requested_value": "on",
  "text": "AI actions · Laundry fan: off → on",
  "reason": "Humidity is 78%; ventilation targets excess moisture.",
  "ts": "2026-12-11T02:01:11+00:00"
}
```

The entity above illustrates the shape, not an authorization to operate a device. Always use the current control inventory's exact ID, type and limits.

| Purpose | MQTT topic / HA entity |
| --- | --- |
| Whole-home summary `{text, ts, display_time_et}` | `intellithings/ai/summary` / `sensor.ai_summary_overall` |
| Compact ET summary timestamp | `sensor.intellithings_ai_updated` |
| Room summary `{text, ts}` | `intellithings/ai/rooms/<summary_key>/summary` |
| Master bedroom summary | `intellithings/ai/rooms/bedroom/summary` |
| Master bedroom room data | `intellithings/demo/master_bedroom` |
| Bedroom emulator display | `intellithings/emu-bedroom/display` |
| Current spotlight `{text, state_id, actions}` | `intellithings/ai/spotlights/<room>` / `sensor.intellithings_spotlight_<room>` |
| Latest 200 confirmed action records | `intellithings/ai/action_history` / `sensor.intellithings_action_history`, attribute `entries` |

Demo room identifiers use `master_bedroom`; summary identifiers follow HA areas and use `bedroom`. Do not silently interchange them. Snapshot IDs are opaque; never pair an older action with a newer state's observations. History intentionally retains old entries, whereas current spotlights expire at a new snapshot. Historical actions without a reason stay without one.

## Deployment and verification

Run from the repository root using its configured local environment. These are deployment commands, not steps required to view the standalone toolkit:

```sh
.venv/bin/python ai/deployment/dashboard/install.py
.venv/bin/python ai/tools/style_zircon_demo.py
```

The HA installer updates `/intellithings-live/home` and backs up its configuration. The Zircon installer copies local assets, generates a derived renderer bundle and preserves vendor originals. Refresh browsers after deploying. Do not recreate the Zircon container casually: custom assets currently live inside it and must be reinstalled after recreation. Never edit a minified vendor bundle directly; use the guarded installer, whose hooks deliberately fail when the expected vendor build changes.

Floorplan changes are separate: `map_zircon_demo.py --spotlights-only` previews narrow action-anchor changes; add `--apply` only when those changes are intended. Ordinary card styling does not need remapping. If changing the persistent watcher code, restart `intellithings-demo-watch.service` in the user systemd session; per-cycle inference processes pick up prompt changes on their next run.

Useful checks:

```sh
.venv/bin/python -m unittest discover -s ai/tests
docker exec -i zircon-proxy node --check < ai/deployment/zircon/demo-cards.js
docker exec -i zircon-proxy node --check < ai/deployment/dashboard/intellithings-live.js
```

Optional browser checks live under `ai/tests/browser/`: `check_zircon_layout.py`, `check_action_reasons.py`, and `check_dashboard_transitions.py`. They require Playwright and `/usr/bin/chromium`; the dashboard transition check also expects local Zircon on port 11200. Current workspace has an optional interpreter at `/tmp/intellithings-browser-venv/bin/python`; it is not a repository dependency or portable install path.

Check desktop/mobile layout, keyboard focus, long reasons, missing/stale readings, multiple actions in one room, state changes, reduced motion, winter/summer Eastern Time, and the logo/toolbar clearances. The whole-home summary belongs on the HA screen; Zircon has no bottom summary card. Reuse existing substantive checks; do not create test suites for static copy changes alone.
