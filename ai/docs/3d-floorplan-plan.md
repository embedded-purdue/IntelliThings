# Demo dashboard

**Dashboard: Zircon3D.** Room topics and payloads live in the [demo device inventory](demo-device-inventory.md); do not maintain another device list here.

## Current status

The saved **Demo overview** profile uses dark mode, visible floors, transparent
low walls, a room-aware temperature heatmap at 25% opacity, and cards without
occlusion. Idle camera rotation starts after 30 seconds. Open:

http://192.168.1.2:11200/offline/viewer/?group=4eWQQeKTkgoW&project=QVlZelQ8Xb7m#vpr&id=intellithings-demo-overview

Eight room overview cards are attached to existing objects. Each shows observed temperature (°C), humidity and occupancy. Clicking opens
the full observed readings, timestamped AI assessment and requested-state helpers. A separate home card shows thinking status, overall AI summary and update time. Conditional indicators show current AI requests in blue and noteworthy device
states in amber. Normal states are hidden.
This uses 18 monitored device objects, below the 25-device limit. Fan rotation and
opening-door model animations are not implemented.

Requested states are intentionally separate from actual readings: the demo master
continues to own `intellithings/demo/<room>`. AI requests only update helpers under
`intellithings/demo/requests/<room>/<field>`, and a time-labeled latest-request line
under `intellithings/ai/intents/<room>`. Requested-state helper values persist for inspection, but active indicators expire
when the demo snapshot changes. They are intent records, not evidence of device
or environmental changes.

Reproduce from the repository root:

```bash
.venv/bin/python ai/tools/register_demo_intents.py --publish
.venv/bin/python ai/tools/map_zircon_demo.py --apply
.venv/bin/python ai/tools/style_zircon_demo.py
```

Mapping IDs live in `ai/config/zircon_demo.json`; the native demo view profile is
`ai/config/zircon_demo_view.json` (saved through the proxy's project-parts endpoint).
Backups precede floorplan updates in `~/.local/state/intellithings/zircon/`.
The proxy save API also syncs the project to the connected Zircon account.
Avoid simultaneous browser edits while applying mappings.

## Validation and remaining checks

The current implementation has been checked against live Home Assistant readings,
room mappings and saved proxy configuration. Offline tests cover request validation,
snapshot expiry, superseded inference and watcher heartbeat expiry. Browser checks
covered 1440px/1920px desktop and 390px phone widths, 240px cards, unavailable/zero
readings, native details, keyboard activation, request priority/expiry and idle
camera start/stop/reduced-motion behaviour. Recheck on the actual booth browser
and monitor after installation or any Zircon upgrade.

The demo is intentionally **intent-only**: a successful action updates a requested
helper in Home Assistant, never the demo master or physical device. Current request
indicators expire on a new snapshot; retained helper values remain available in
details. Unknown/unavailable readings must remain distinguishable from zero.
Model animations for fans/doors remain optional future work.

## References

- [Demo device inventory](demo-device-inventory.md): room-topic payloads and remaining integration decisions.
- [HA entity contract](../../docs/interfaces/ha-entities.md): existing entities and MCP controls; older proposed lists are marked separately.
- [MQTT contract](../../docs/interfaces/mqtt.md): existing interfaces; proposed demo section still needs synchronization with the inventory.
- [Zircon3D documentation](https://zircon3d.com/docs): installation and Designer instructions.

The scoped CSS/JS under `ai/deployment/zircon/` fixes native floating-card text
width and docks cards in two room-ordered side columns on wide booth monitors.
Curved connector lines and anchor dots follow the model during camera movement;
blue lines mark AI requests and amber lines mark noteworthy states. Active request and attention indicators
appear first in each column, above ordinary room cards. Overflowing columns scroll independently, and
windows below 1050px use a single right column. Native card clicks and detail
panels remain available. These assets target
the installed Zircon 3.0.0 bundle. Rerun `style_zircon_demo.py` after recreating
the container; a normal container restart preserves them. Original page HTML is
backed up alongside the floorplan. Check the selectors after upgrading Zircon.

## Conditional indicators and snapshot-triggered inference

`intellithings-demo-watch.service` polls the demo master's read-only `/api/state`
every second, groups each completed snapshot using its sequence and values, and
queues one pipeline run after a short settling delay. It waits for an existing
run to finish rather than overlapping runs. The five-minute timer remains a
fallback. Rolling, offline, pending, assessing, completed-with-request, and
completed-without-request states appear in the Home AI panel.

Each snapshot is recorded in `demo_cycle.json`. Requests are associated with that
snapshot in `demo_intent.json`; multiple requests in the same snapshot are kept.
Old requests disappear from the indicators when the next state arrives, though
the underlying Requested helpers retain their values. A superseded model result
is discarded. A stale tool call cannot write a helper, and a state change during
a service call prevents that request from being displayed as current. A ten-second
watcher heartbeat expiry also invalidates the current snapshot.

Noteworthy conditions are observable device states: garage door open, front door
unlocked, oven/microwave running, or an open window while AC is cooling. These
are attention indicators, not hazard classifications. A current AI request takes
precedence over the room's attention text and states the observed → requested value.
The full requested/observed values remain available in the room details.

Presentation topics (retained, QoS 1):
- `intellithings/ai/spotlights/<room>`: conditional indicator and snapshot ID.
- `intellithings/ai/demo_cycle_status`: assessment phase and snapshot ID.
- `intellithings/ai/intents/<room>`: latest room request or cleared state.

Install after registering the display sensors and updating the map/style:

```bash
# Set DEMO_STATE_WATCH_ENABLED=1 and DEMO_MASTER_URL in the root .env first.
cp ai/deployment/systemd/intellithings-demo-watch.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now intellithings-demo-watch.service
```

## Temperature heatmap

The Demo overview selects the Temperature layer (`rkqaX00R`). Each of the eight
room overview **device** anchors supplies its room's observed temperature (and
humidity for the Humidity layer). Area-only roles do not supply samples in
Zircon 3.0.0. Room Heatmap is enabled on the six enclosed areas and the main
open-plan area, so bedroom/bathroom/laundry/office/garage readings do not bleed
through walls. Kitchen and living room share an open-plan polygon and interpolate
between their two readings. With one sensor per enclosed room, its colour is
uniform; this does not imply multiple measured temperatures within that room.
No additional device objects are needed.

`style_zircon_demo.py` also installs a guarded, derived renderer bundle using
`zircon_heatmap_style.py`: heatmap alpha 0.25, transparent blending, and no depth
writes. Vendor bundles remain untouched and backups are retained. This is needed
because this Zircon version hardcodes opaque heatmap shaders. Rerun the installer
after container recreation; it fails if the expected renderer signature changes.
The saved view profile enables Temperature by default. Reload the viewer after
installing; select None in the layer menu to hide the heatmap.

## Dashboard-matched overlays

The demo profile defaults to dark theme, visible true-colour floors and the
Temperature layer. Overlay assets use the parent dashboard's locally hosted
Space Grotesk font and scoped `.intellithings-overlay` grayscale tokens. Compact
room buttons show occupancy plus observed temperature/humidity; Enter, Space or
click opens the original Zircon inspector, retaining all readings, AI assessments
and requested controls. Requests are explicitly intent records. Home assessment
keeps its generation timestamp, marks previous content while assessing, and
marks timestamps older than ten minutes stale. Unknown readings show an em dash;
zero remains a reading. Native expanded inspector layout is retained rather than
reimplementing the third-party controls. On phone widths the scrolling card rail
starts below the centre of the scene to preserve space for camera gestures.

Active indicators sort to the top of each rail: requested intent first (blue
arrow icon and leader arrowhead), attention second (amber), then normal room
cards in stable room order. New indicator text scrolls its rail back to the top;
unchanged indicators do not interrupt browsing. Expired snapshot indicators hide
through the existing state binding. The model prompt asks for one justified,
available requested change instead of leaving that same recommendation only in
prose; it does not force a request or relax validation or snapshot expiry.

## Idle camera orbit

The viewer's `demo-orbit.js` starts rotating after 30 seconds without viewer
interaction, at 2 degrees/second. It changes only the horizontal camera angle,
retaining the current target, elevation and zoom. Pointer movement/down, wheel,
touch, keyboard and focus activity reset the timer. Hidden tabs, held pointers,
native expanded inspectors and dialogs suspend the orbit. The Auto orbit button
pauses/enables it; reduced-motion preference starts paused. It runs only in the
viewer, never Designer, and sensor updates do not reset inactivity or reload it.

Zircon has native continuous rotation but no idle timer/public camera API here.
The existing guarded derived-bundle installer adds one React effect at the native
camera hook, calling the idle controller and the existing camera rotate method.
Native continuous Auto Rotate remains available; the idle effect runs only while
that setting is off. Vendor files and saved camera positions remain unchanged.
Rerun `style_zircon_demo.py` after recreating the container; a changed camera hook
signature fails installation instead of guessing at a new bundle.
