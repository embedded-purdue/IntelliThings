# Demo dashboard

**Dashboard: Zircon3D.** Room topics and payloads live in the [demo device inventory](demo-device-inventory.md); do not maintain another device list here.

## Current status

The saved **Demo overview** profile uses dark mode, visible floors, transparent
low walls, a room-aware temperature heatmap at 25% opacity, and cards without
occlusion. Idle camera rotation starts after 5 seconds. Open:

http://192.168.1.2:11200/offline/viewer/?group=4eWQQeKTkgoW&project=QVlZelQ8Xb7m#vpr&id=intellithings-demo-overview

Zircon emphasizes agent actions: current requests appear in blue and noteworthy
observed conditions in amber. Cards show the room, requested state transition,
and a previous-to-target label. Room-reading cards and the home AI overview
are hidden; HA supplies those measurements and assessments. The temperature
heatmap remains visible, and an IntelliThings logo card identifies the overlay.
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
action buttons show requested changes or observed conditions; Enter, Space or
click opens the native inspector. Cards choose a side and vertical order from
their anchors' projected positions as the floorplan rotates. A small centre
hysteresis prevents side flicker. Curved connectors are checked for intersections and suppressed when needed, with
hover/focus giving a card's connector priority. Overflowing rails scroll. Rails begin
below the measured logo bounds, including after resizing and font loading. Changed
action cards fade and grow from their room anchor over 500 ms; reduced-motion
users see immediate updates. Locally hosted Google Material SVG icons identify
switch actions and temperature targets, with a generic adjustment icon as fallback.

The model may request up to eight distinct justified changes in one batch.
Validation rejects duplicate targets and invalid batches before execution, and
all results return to the model before its final descriptive room summaries.

Optional browser layout regression (Playwright and Chromium required):
`python ai/tests/browser/check_zircon_layout.py`.

## Idle camera orbit

The viewer's `demo-orbit.js` starts rotating after 5 seconds without viewer
interaction, at 2 degrees/second. It changes only the horizontal camera angle,
retaining the current target, elevation and zoom. Pointer movement/down, wheel,
touch, keyboard and focus activity reset the timer. Hidden tabs, held pointers,
native expanded inspectors and dialogs suspend the orbit. Reduced-motion preference
disables it; there is no separate auto-orbit control card. It runs only in the
viewer, never Designer, and sensor updates do not reset inactivity or reload it.

Zircon has native continuous rotation but no idle timer/public camera API here.
The existing guarded derived-bundle installer adds one React effect at the native
camera hook, calling the idle controller and the existing camera rotate method.
Native continuous Auto Rotate remains available; the idle effect runs only while
that setting is off. Vendor files and saved camera positions remain unchanged.
Rerun `style_zircon_demo.py` after recreating the container; a changed camera hook
signature fails installation instead of guessing at a new bundle.


### Stable action overlays

Compact cards live in a separate screen overlay; native Zircon labels provide
only their projected anchor and click handler. This avoids feeding card size and
docking translations back into the 3D label position. Card positions ease toward
their rail slots, and vertical ordering has a 24px tolerance before swapping.
Removed or inactive cards leave a non-interactive snapshot that fades in place
for 260ms. There is no footer row; the whole card remains clickable. Reduced-motion
preferences bypass entrance/exit animations and position interpolation.


### Room connector destinations

`spotlight_anchors` uses one ceiling light per room. The laundry has a matching
ceiling-light model added at the room centre because its original plan contained
only appliances. Household-wide activity keeps its entrance anchor. Apply these
bindings with `map_zircon_demo.py --spotlights-only --apply`; this preserves
existing geometry and heatmap roles and backs up the original plan.

### Viewer transitions and action display

Zircon shows the logo, action/attention cards and heatmap; the whole-home summary remains on the separate HA screen. No bottom summary, logo activity caption or auto-orbit control card is displayed. Idle orbit uses animation-frame updates at 2 degrees/second with a 1.2-second acceleration after five seconds idle. Heatmap samples blend over 1.6 seconds; only displayed scalar values are interpolated. A changed sample layout uses the native immediate update. Reduced motion disables these transitions. Renderer hooks are version-checked and originals remain intact.

The HA admin dashboard places the latest home summary above the floorplan, a retained activity timeline on the right, and compact room cards below. Successful target actions are persisted across snapshots in `action_history.json` and published as the `sensor.intellithings_action_history` attributes, bounded to the latest 200 entries. History begins when this feature is installed; previous cycles cannot be reconstructed. Each new confirmed action records a required, single-line reason of at most 130 characters. Zircon renders each reason beneath its matching action, and HA retains it in activity history. Earlier entries without reasons remain unchanged. Spotlight attributes carry complete structured actions separately from the 255-character sensor state; stale snapshots and warning cards do not carry action explanations. The guarded sensor-row renderer hook exposes only these action attributes to the card overlay.
