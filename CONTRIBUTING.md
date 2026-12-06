# Contributing to IntelliThings

How we branch, commit and review. How the subteams split work and hand off to each other
is in [`docs/Collaboration_Guidelines.md`](docs/Collaboration_Guidelines.md).

## Workflow

**Issue → Branch → Change → Test → Pull Request → Review → Merge**

## Branching model

Two-tier model. Keep `main` demo-ready.

```
main      ●────────────────●────────────────●      protected, always demo-ready
           ╲              ╱                ╱
dev         ●──●──●──●──●──●──●──●──●──●──●        integration branch
             ╲    ╱   ╲       ╱
feature       ●──●     ●─────●                     your work
```

| Branch | Purpose | Who pushes |
|---|---|---|
| `main` | Stable, working, demo-ready. Tagged at milestones. | Nobody directly — PR from `dev` only |
| `dev` | Integration. Everything merges here first. | Via PR from feature branches |
| `<team>/<desc>` | Your actual work | You |

Prefix feature branches with your team: `software/`, `hardware/`, `ai/` or `docs/`, and
`demo/` for demo mode work. Lowercase, hyphens, short: `software/sht41-driver`,
`ai/openrouter-tests`, `demo/demo-master`.

## Commit messages

Format: `<area>: <what changed>`, where the area is `software`, `hardware`, `ai`, `docs` or
`demo`.

```
software: add SHT41 temperature/humidity driver
hardware: fix I2C pull-up values on sensor sheet
ai: add MQTT entities for emulator nodes
docs: fix MQTT payload field names
```

Present tense, lowercase after the colon, no trailing period. Small commits. Explain *why*
in the body if it isn't obvious from the diff.

## Pull requests

1. **Target `dev`**, not `main`.
2. Link the issue ("Closes #12") and fill out the PR template — what changed, how you
   tested it, anything you're unsure about.
3. **At least one review** before merge. CODEOWNERS requests the subteam lead
   automatically; the two PMs, @spicybutter and @rakkicow, are code owners on every
   path and can approve any PR.
4. **Contract changes** (anything in `docs/interfaces/`) need a review from **each affected
   team's lead**.
5. Keep PRs small. Draft PRs are welcome.

Merges into `main` happen at milestones, from `dev`, once the pipeline works end to end.

## Shared contracts

A contract (pin map, MQTT schema, display VP map, HA entities) is **written in
`docs/interfaces/` before anyone builds against it**, and changed only after the teams on
both sides agree.

## Code style

- **Rust (firmware):** run `cargo fmt` and `cargo clippy` before opening a PR. Test on Rig S.
- **Python (agent):** PEP 8, formatted with `black`.
- **YAML (Home Assistant):** 2-space indent.
- Comment the *why*, not the *what*.

## Hardware files

- Each KiCad hierarchical sheet (Power / MCU / I/O) has one owner at a time — **never two
  people editing the same sheet at once**; schematic files don't merge well.
- Keep every symbol and footprint the project uses in `hardware/`, so nobody's personal
  library breaks the build.
- **Commit** schematics, layouts, CAD source, BOMs. **Don't commit** re-exportable output:
  gerbers, STLs, build output, autosave/backup files. `.gitignore` covers the common ones.

## Secrets

**Never commit** Wi-Fi passwords, HA tokens, OpenRouter / AWS keys, chat bot tokens or
webhook secrets — not in code, not in config, not "temporarily."

- **Node firmware:** Wi-Fi settings go in the local, gitignored
  `software/firmware/.cargo/esp-config.toml` and are compiled into the firmware. That's fine
  for the prototype, but don't share firmware images that contain real credentials.
- **AI pipeline on the Pi:** HA token and OpenRouter key in the gitignored root `.env`
  (template: `.env.example`).
- **Emulator ESP32 and demo master:** Wi-Fi and broker login in their gitignored
  `sdkconfig.local`.
- **Home Assistant:** `secrets.yaml` (gitignored), referenced with `!secret`.
- **Shared team accounts and passwords:** the team's shared Google Drive folder, never Git.

If you commit a secret by accident, tell a lead immediately and rotate it. Deleting it in a
follow-up commit doesn't help — it stays in git history.
