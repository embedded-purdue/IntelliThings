# IntelliThings UI

The HA and Zircon dashboards use custom HTML, CSS and vanilla JavaScript, not an off-the-shelf UI framework. This portable kit documents and reproduces their shared style; it is not a runtime dependency of the existing dashboards.

## How it is made

- Near-black page (`#0c0c0c`), dark cards (`#141414`), subtle borders (`#292929`), white text and grey supporting copy (`#a3a3a3`).
- Space Grotesk: 400 body, 500 headings, 600 readings. Small metadata, clear numeric readings.
- 8px spacing base, 6px card radius, flat surfaces without shadows.
- Blue (`#60a5fa`) for agent actions; amber (`#e8b86d`) for warnings. Always include explicit text, not colour alone.
- Compact action cards contain the room, action, Material icon and short explanation underneath. Use textContent for model/entity strings.
- White IntelliThings logo without captions. Gentle text fades and smooth entrances/exits; respect reduced motion.
- Room summaries and individual action reasons are limited to 130 characters; whole-home summaries to 255. Reasons describe observed conditions and intended benefits, never invented outcomes.

**HA:** a custom Lovelace element with Shadow DOM. Whole-home summary above the floorplan, activity history alongside, compact room cards below.

**Zircon:** the existing 3D renderer plus a custom overlay for action cards, curved connectors and logo. Guarded renderer patches smooth orbit and heatmap transitions. Room connectors point to ceiling lights. There is no bottom home-summary card or auto-orbit control card; idle orbit still runs.

## Reuse

Open `index.html` for the component gallery. It is sample content only and never connects to devices. Copy `toolkit.css`, optional `toolkit.js` and `assets/`; wrap content in `.it-ui`. No build step required. The gallery includes a generic summary component for the HA/separate summary screen, not for the current Zircon layout.

`tokens.json` holds design values. `toolkit.js` provides text fades, short Eastern Time formatting and action-icon selection. CSS tokens are copied explicitly; keep CSS and JSON synchronized. For Shadow DOM, include the stylesheet and `.it-ui` wrapper inside the shadow root.

See [INTEGRATION.md](INTEGRATION.md) for existing source files, MQTT contracts, deployment and checks. The current dashboards remain authoritative for integration behavior. Keep the preview responsive at 390px and 1512px, use native controls with visible focus, and render missing readings as `—` rather than zero.

Space Grotesk includes its OFL license under `assets/fonts/`. Material icons include their Apache 2.0 license under `assets/icons/`. The IntelliThings logo comes from this repository; no separate brand redistribution permission is implied.
