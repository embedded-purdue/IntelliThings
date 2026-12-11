# Scheduled pipeline

## Background pipeline

`ai/main.py` collects fresh context, requests recommendations from Purdue GenAI
Studio with OpenRouter fallback,
optionally executes one configured MCP turn-on action, and updates the dashboard
summary, room-specific MQTT displays, and shared thinking status. The systemd user timer runs the full pipeline after user-manager startup
and every five minutes. Each run opens fresh MCP connections and loads the root
`.env`, so credential changes take effect on the next run.

Runtime files default to `~/.local/state/intellithings/mcp/` (or
`$XDG_STATE_HOME/intellithings/mcp/`). See the
[output file table](../../docs/inference.md#outputs-and-failures) for snapshots, model
responses, discovery, actions, and stage statuses. Check statuses and timestamps
before treating a saved result as current.

Install on a Pi where the repository is at `~/IntelliThings` and the virtualenv
and `.env` have been set up as in [local pipeline setup](../../README.md#current-local-python-pipeline):

```bash
mkdir -p ~/.config/systemd/user
cp ai/deployment/systemd/intellithings-context.* ~/.config/systemd/user/
loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable --now intellithings-context.timer
systemctl --user start intellithings-context.service
```

Lingering starts the user's service manager at boot without an interactive login.
For a different checkout location, edit `WorkingDirectory` and `ExecStart` in the
installed service. Home Assistant may still be starting on the first attempt;
failed requests are retried on the next five-minute tick. Each run has a 60-second
collection budget, a 45-second inference budget (including the start status),
parallel dashboard and MQTT publication with 10-second deadlines, a 2-second
stop-status deadline, and a 120-second systemd limit. The startup status reset
runs concurrently with collection. Timer runs cannot overlap. After updating
an installed unit, copy it again and run `systemctl --user daemon-reload`.

```bash
systemctl --user list-timers intellithings-context.timer
journalctl --user -u intellithings-context.service -n 30 --no-pager
cat ~/.local/state/intellithings/mcp/latest.json
# Run a full cycle now:
systemctl --user start intellithings-context.service
# Stop scheduled pipeline runs:
systemctl --user disable --now intellithings-context.timer
```


## Demo snapshot watcher

For intent-only demos, also install `intellithings-demo-watch.service` and set
`DEMO_INTENTS_ENABLED=1`, `DEMO_STATE_WATCH_ENABLED=1`, and `DEMO_MASTER_URL` in
`.env`. The watcher reads the demo HTTP API, triggers assessment after a stable
new snapshot, and publishes current request/attention indicators. It waits for
an active pipeline run to finish. The five-minute timer remains a fallback.

```bash
cp ai/deployment/systemd/intellithings-demo-watch.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now intellithings-demo-watch.service
journalctl --user -u intellithings-demo-watch.service -n 30 --no-pager
# Disable both sources of future automatic assessments:
systemctl --user disable --now intellithings-demo-watch.service intellithings-context.timer
```

Restart the watcher after changing its environment settings. Disabling these
triggers does not cancel an already-running assessment. See the
[floorplan guide](../../docs/3d-floorplan-plan.md) for snapshot expiry and setup.

### Zircon session recovery

The optional `../zircon/zircon-watchdog.timer` checks the running `zircon-proxy`
container every minute using `/proxy/load_proxy`. It requires JSON `status: ok`,
so an HTTP 200 from the static web page cannot hide a failed cloud session.
After a two-minute startup grace period, three consecutive failed checks trigger
`docker restart`. Stopped containers are left alone. Each restart resets the grace
period and failure count, limiting retries during an extended network outage.
This host-side check preserves dashboard files inside the existing container.

Install as the user who can run Docker:

```sh
mkdir -p ~/.local/lib/zircon-watchdog ~/.config/systemd/user
cp ai/deployment/zircon/watchdog.py ~/.local/lib/zircon-watchdog/
cp ai/deployment/zircon/zircon-watchdog.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now zircon-watchdog.timer
```

User lingering must be enabled for this timer to run before login
(`loginctl show-user "$USER" -p Linger`; an administrator can enable it with
`loginctl enable-linger "$USER"`). Docker must also be enabled at boot, and the
container should retain its `unless-stopped` restart policy.

Check `systemctl --user status zircon-watchdog.timer` and
`~/.local/state/zircon-watchdog/status.json` for timer and failure status.
Disable recovery with `systemctl --user disable --now zircon-watchdog.timer`.
