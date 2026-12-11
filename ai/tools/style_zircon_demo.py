"""Install scoped card CSS for the current Zircon 3.0.0 build; rerun after container recreation."""

from pathlib import Path
import subprocess
import json
import re
import hashlib
import httpx
from zircon_heatmap_style import install_heatmap_opacity

AI = Path(__file__).resolve().parents[1]
backup = Path.home() / ".local/state/intellithings/zircon"
backup.mkdir(parents=True, exist_ok=True)
for page in ("viewer", "designer"):
    remote = f"/app/pages/{page}/index.html"
    original = subprocess.check_output(
        ["docker", "exec", "zircon-proxy", "cat", remote]
    ).decode()
    saved = backup / f"{page}-index-before-demo-style.html"
    if not saved.exists():
        saved.write_text(original)
    original = install_heatmap_opacity(page, original, backup)
    # Replace old tags with content-versioned URLs so refresh loads new assets.
    original = re.sub(r'<(?:script|link)\b[^>]*data-intellithings-(?:demo|orbit)="1"[^>]*>(?:</script>)?', '', original)
    versions = {asset: hashlib.sha256((AI / 'deployment/zircon' / asset).read_bytes()).hexdigest()[:12]
                for asset in ('demo-cards.css', 'demo-cards.js', 'demo-orbit.js')}
    marker = f'<link rel="stylesheet" href="demo-cards.css?v={versions["demo-cards.css"]}" data-intellithings-demo="1">'
    script = f'<script defer src="demo-cards.js?v={versions["demo-cards.js"]}" data-intellithings-demo="1"></script>'
    if script not in original:
        original = original.replace("</head>", script + "</head>")
    if page == "viewer":
        orbit = (
            f'<script defer src="demo-orbit.js?v={versions["demo-orbit.js"]}" data-intellithings-orbit="1"></script>'
        )
        if orbit not in original:
            original = original.replace("</head>", orbit + "</head>")
        subprocess.run(
            [
                "docker",
                "cp",
                str(AI / "deployment/zircon/demo-orbit.js"),
                "zircon-proxy:/app/pages/viewer/demo-orbit.js",
            ],
            check=True,
        )
    updated = (
        original
        if marker in original
        else original.replace("</head>", marker + "</head>")
    )
    if "</head>" not in updated:
        raise ValueError("Unexpected Zircon HTML; no changes applied")
    subprocess.run(
        ["docker", "exec", "-i", "zircon-proxy", "sh", "-c", "cat > " + remote],
        input=updated,
        text=True,
        check=True,
    )
    subprocess.run(['docker', 'cp', str(AI.parent / 'docs/assets/logo/IntelliThings-logo-horizontal-white.svg'),
                    f'zircon-proxy:/app/pages/{page}/IntelliThings-logo-horizontal-white.svg'], check=True)
    subprocess.run(['docker', 'cp', str(AI / 'deployment/zircon/icons'),
                    f'zircon-proxy:/app/pages/{page}/'], check=True)
    for asset in ("SpaceGrotesk.ttf", "OFL.txt"):
        subprocess.run(
            [
                "docker",
                "cp",
                str(AI / "deployment/dashboard/fonts" / asset),
                f"zircon-proxy:/app/pages/{page}/{asset}",
            ],
            check=True,
        )
    subprocess.run(
        [
            "docker",
            "cp",
            str(AI / "deployment/zircon/demo-cards.js"),
            f"zircon-proxy:/app/pages/{page}/demo-cards.js",
        ],
        check=True,
    )
    subprocess.run(
        [
            "docker",
            "cp",
            str(AI / "deployment/zircon/demo-cards.css"),
            f"zircon-proxy:/app/pages/{page}/demo-cards.css",
        ],
        check=True,
    )
print("Card styling installed; original HTML backed up. Refresh the viewer.")
mapping = json.loads((AI / "config/zircon_demo.json").read_text())
profile = json.loads((AI / "config/zircon_demo_view.json").read_text())
url = (
    f"http://127.0.0.1:11200/offline/api/pub/groups/{mapping['group']}/projects/"
    f"{mapping['project']}/parts/{profile['id']}"
)
response = httpx.put(url, json=profile, timeout=20)
response.raise_for_status()
response = httpx.get(url, timeout=20)
response.raise_for_status()
if response.json() != profile:
    raise RuntimeError("View profile read-back differs from saved configuration")
print(
    "Demo overview temperature profile and 25% heatmap opacity installed and verified."
)
