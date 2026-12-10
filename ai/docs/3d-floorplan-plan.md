# Demo dashboard

**Dashboard: Zircon3D.** Room topics and payloads live in the [demo device inventory](demo-device-inventory.md); do not maintain another device list here.

## Current status

The saved **Demo overview** profile uses a neutral floor, transparent low walls,
no heatmap, and visible cards without occlusion. Open:

http://192.168.1.2:11200/offline/viewer/?group=4eWQQeKTkgoW&project=QVlZelQ8Xb7m#vpr&id=intellithings-demo-overview

Eight room overview cards are attached to existing objects. Each shows a labeled
line with measured temperature (°C), humidity and occupancy, the room's AI summary,
and its latest requested change. Clicking opens the full observed readings and
requested-state helpers. A separate home card shows thinking status, overall AI summary and update time. Two featured device cards show labeled actual states.
This uses 11 monitored device objects, below the 25-device limit. Fan rotation and
opening-door model animations are not implemented.

Requested states are intentionally separate from actual readings: the demo master
continues to own `intellithings/demo/<room>`. AI requests only update helpers under
`intellithings/demo/requests/<room>/<field>`, and a time-labeled latest-request line
under `intellithings/ai/intents/<room>`. Requests persist across scenario changes;
they are intent records, not evidence of device or environmental changes.

Reproduce from the repository root:

```bash
.venv/bin/python ai/tools/register_demo_intents.py --publish
.venv/bin/python ai/tools/map_zircon_demo.py --apply
.venv/bin/python ai/tools/style_zircon_demo.py
```

Mapping IDs live in `ai/config/zircon_demo.json`; the native neutral view profile is
`ai/config/zircon_demo_view.json` (saved through the proxy's project-parts endpoint).
Backups precede floorplan updates in `~/.local/state/intellithings/zircon/`.
The proxy save API also syncs the project to the connected Zircon account.
Avoid simultaneous browser edits while applying mappings.

Nov 15: the Zircon3D viewer is embedded in the Central Dashboard view of the Intellithings Dashboard (iframe to the proxy on port 11200) and shows the house. Zircon is still set to Metric (temperature heatmap legend 10–30 °C), while HA shows °F. Switch Zircon to imperial and set the heatmap range in °F.

## Remaining work

1. Verify an existing HA sensor appears in Zircon3D and its value updates when HA receives a new reading.
2. Create HA entities from the agreed demo room topics and assign them to the matching HA areas. Keep demo and real sensor context distinguishable. Done (Nov 15): 126 `intellithings_demo_*` entities in 8 areas; see the [HA entity mapping](demo-device-inventory.md#ha-entity-mapping).
3. Build the room layout in Zircon3D and bind each displayed value to its HA entity. Start with temperature, humidity, occupancy, and ceiling-light state.
4. Add air-quality readings and the remaining device states from the inventory. Use simple labels/cards where an animation is unavailable; animations are optional.
5. Show the overall AI summary and thinking status alongside the room view. Add HA history/logbook for observed changes; use the agent's action records to distinguish attempted commands from confirmed outcomes.
6. Test on the actual booth monitor/browser and save reproducible HA and proxy deployment configuration under `ai/deployment/home_assistant/`, excluding credentials.

The dashboard displays HA state. Agent commands must reach the simulator, and resulting state changes must return through MQTT to HA. A dashboard toggle or AI summary alone does not establish that the simulated environment changed. The current agent's single turn-on action needs extending for the planned controls.

## Done when

- Each room shows its current readings, occupancy, and implemented device states.
- A changed demo MQTT payload updates the corresponding HA entity and dashboard view.
- An implemented AI action changes simulator state and that confirmed state appears on the dashboard.
- Unknown/unavailable values are visibly distinct from normal readings; stale-data handling is tested.
- The booth display runs smoothly and another teammate can reproduce the setup.

## References

- [Demo device inventory](demo-device-inventory.md): room-topic payloads and remaining integration decisions.
- [HA entity contract](../../docs/interfaces/ha-entities.md): existing entities and MCP controls; older proposed lists are marked separately.
- [MQTT contract](../../docs/interfaces/mqtt.md): existing interfaces; proposed demo section still needs synchronization with the inventory.
- [Zircon3D documentation](https://zircon3d.com/docs): installation and Designer instructions.

The scoped CSS/JS under `ai/deployment/zircon/` fixes native floating-card text
width and offsets overlapping cards on wide booth monitors. These assets target
the installed Zircon 3.0.0 bundle. Rerun `style_zircon_demo.py` after recreating
the container; a normal container restart preserves them. Original page HTML is
backed up alongside the floorplan. Check the selectors after upgrading Zircon.
