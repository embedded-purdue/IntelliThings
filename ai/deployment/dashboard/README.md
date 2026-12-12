# IntelliThings Live dashboard

Open **http://192.168.1.2:8123/intellithings-live/home**, or select
**IntelliThings Live** in the Home Assistant sidebar. This is a separate dashboard;
`intellithings-dashboard` and its Bedroom view are preserved.

The custom Lovelace card uses local HTML/CSS/JavaScript with Home Assistant's live
`hass.states` data. No HACS dependency, external scripts, or credentials are embedded.
Sensor and AI text is rendered as text, not executable HTML. Tap a reading to open
Home Assistant's entity details. The card does not call device control services.

## Layout

- Four home statistics: occupied rooms, highest room CO2, highest room PM2.5, open windows.
- Zircon iframe: minimum 760px high on desktop, 640px on tablets, 520px on phones;
  full-screen and direct-view buttons. State updates do not recreate the iframe.
- Home AI summary, thinking/idle status, generation age and disconnected indication.
- Home occupancy, front/garage doors, doorbell motion and available sensor count.
- Eight room cards with current temperature, humidity, CO2, PM2.5, occupancy and AI
  assessment. Expand each card for VOC, light, distance, PM1, PM10, device states and
  any recorded AI request. HA's reported units are used, including Fahrenheit/inches.

Summary age uses the MQTT `ts` attribute; idle does not imply success. Summaries
older than `stale_after_seconds` (default 600) are flagged for freshness. Counts
exclude unavailable states, and the availability counts show incomplete coverage.
Measurements are demo observations; requested changes are not measurements.

## Customize and install

Edit [`intellithings-live.js`](intellithings-live.js):

- `build()` contains the HTML blocks and scoped CSS. Colours are near `:host`.
- `.frame` and the media queries control the iframe height.
- `ROOMS` defines room names and their HA summary keys.
- `METRICS` and `update()` define live readings and their rendering.
- The new dashboard's card configuration supports `zircon_url` and
  `stale_after_seconds`; it can also be edited in HA's dashboard raw configuration.

From the repository root:

```bash
.venv/bin/python ai/deployment/dashboard/install.py
```

The installer copies the card into `/config/www/intellithings/`, registers a
versioned JavaScript module resource, and creates/updates only `intellithings-live`
through supported HA WebSocket APIs. It verifies the saved config and checks that
the original dashboard config is unchanged. A normal browser refresh loads the
updated resource; try a hard refresh if the previous resource is cached.

On a new HA installation, creating `www` requires one HA restart before `/local`
assets are served. The installer reports this instead of restarting HA itself.
The initial project installation has already completed that restart.

Each installation saves the original and previous Live dashboard configuration
inside the HA container under `/config/dashboard-backups/`. Restore a prior Live
configuration through HA's raw dashboard editor if needed. To remove the new view,
delete **IntelliThings Live** from **Settings → Dashboards**; the original remains.

The embedded Zircon URL uses the project LAN address. Remote clients need access to
both HA and Zircon; when HA is served over HTTPS, use an HTTPS Zircon URL too.

## Brand styling

The dashboard uses scoped grayscale design tokens, an 8px spacing grid, 6px
panel corners, and locally hosted Space Grotesk with tabular numerals. The supplied
white horizontal logo is copied unchanged from `docs/assets/logo/` onto a dark
header. Font licensing is included in `fonts/OFL.txt`. No CDN is needed at runtime.
The four main statistics share a single divided overview. Room measurements use
separate value/unit typography; assessments and recorded requests remain secondary.
The Zircon overlay shares these tokens and font, with compact room readings,
priority request/attention cards, temperature heatmap and idle camera orbit.
See the [floorplan deployment guide](../../docs/3d-floorplan-plan.md).
