"""Install the separate IntelliThings Live dashboard on the project's HA container.

Run from the repo root: .venv/bin/python ai/deployment/dashboard/install.py
Uses supported HA WebSocket APIs; never changes intellithings-dashboard.
Creates/updates only intellithings-live. Assets are installed under /config/www.
If www was created after HA started, restart HA once, then rerun this installer.
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
ASSET = Path(__file__).with_name("intellithings-live.js")


def main():
    load_dotenv(ROOT / ".env")
    base = os.environ["HA_BASE_URL"].rstrip("/")
    token = os.environ["HA_LONG_LIVED_TOKEN"]
    version = hashlib.sha256(ASSET.read_bytes()).hexdigest()[:12]
    resource_url = f"/local/intellithings/intellithings-live.js?v={version}"
    subprocess.run(
        ["docker", "exec", "homeassistant", "mkdir", "-p", "/config/www/intellithings"],
        check=True,
    )
    subprocess.run(
        [
            "docker",
            "cp",
            str(ASSET),
            "homeassistant:/config/www/intellithings/intellithings-live.js",
        ],
        check=True,
    )
    subprocess.run(
        [
            "docker",
            "exec",
            "homeassistant",
            "mkdir",
            "-p",
            "/config/www/intellithings/fonts",
        ],
        check=True,
    )
    for source in list(ASSET.parent.joinpath("fonts").glob("*")) + [
        ROOT / "docs/assets/logo/IntelliThings-logo-horizontal-black.svg",
        ROOT / "docs/assets/logo/IntelliThings-icon-black.svg",
        ROOT / "docs/assets/logo/IntelliThings-logo-horizontal-white.svg",
    ]:
        destination = (
            "/config/www/intellithings/"
            + ("fonts/" if source.parent.name == "fonts" else "")
            + source.name
        )
        subprocess.run(
            ["docker", "cp", str(source), "homeassistant:" + destination], check=True
        )
    response = httpx.get(base + resource_url, timeout=15)
    if response.status_code != 200 or response.content != ASSET.read_bytes():
        raise SystemExit(
            "Local asset is not served yet. Restart Home Assistant once to register /config/www, then rerun."
        )
    config = {
        "views": [
            {
                "title": "Home",
                "path": "home",
                "type": "panel",
                "cards": [
                    {
                        "type": "custom:intellithings-live",
                        "zircon_url": "http://192.168.1.2:11200/offline/viewer/?group=4eWQQeKTkgoW&project=QVlZelQ8Xb7m#vpr&id=intellithings-demo-overview",
                        "stale_after_seconds": 600,
                    }
                ],
            }
        ]
    }
    # Reuse HA's installed aiohttp client. Credentials go through stdin, never arguments or files.
    script = """
import asyncio,json,sys,aiohttp
from pathlib import Path
from datetime import datetime,timezone
async def main():
 d=json.load(sys.stdin)
 async with aiohttp.ClientSession() as s:
  async with s.ws_connect(d['base']+'/api/websocket') as ws:
   await ws.receive_json()
   await ws.send_json({'type':'auth','access_token':d['token']})
   if (await ws.receive_json())['type']!='auth_ok':raise RuntimeError('HA authentication failed')
   seq=0
   async def command(kind,**fields):
    nonlocal seq
    seq+=1
    await ws.send_json({'id':seq,'type':kind,**fields})
    while True:
     r=await ws.receive_json()
     if r.get('id')!=seq:continue
     if not r.get('success'):raise RuntimeError(str(r.get('error')))
     return r.get('result')
   original=await command('lovelace/config',url_path='intellithings-dashboard')
   dashboards=await command('lovelace/dashboards/list')
   exists=any(x['url_path']=='intellithings-live' for x in dashboards)
   previous=await command('lovelace/config',url_path='intellithings-live') if exists else None
   backup=Path('/config/dashboard-backups')
   backup.mkdir(exist_ok=True,mode=0o700)
   path=backup/('intellithings-live-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')
   path.write_text(json.dumps({'original_dashboard':original,'previous_live_dashboard':previous},indent=2))
   path.chmod(0o600)
   resources=await command('lovelace/resources/list')
   matching=[x for x in resources if x['url'].split('?')[0]=='/local/intellithings/intellithings-live.js']
   if matching:
    if matching[0]['url']!=d['resource_url']:
     await command('lovelace/resources/update',resource_id=matching[0]['id'],url=d['resource_url'],res_type='module')
   else:
    await command('lovelace/resources/create',url=d['resource_url'],res_type='module')
   if not exists:
    await command('lovelace/dashboards/create',url_path='intellithings-live',title='IntelliThings Live',icon='mdi:home-analytics',show_in_sidebar=True,require_admin=False)
   if exists and await command('lovelace/config',url_path='intellithings-live')!=previous:
    raise RuntimeError('New dashboard changed during preparation; retry to preserve edits')
   await command('lovelace/config/save',url_path='intellithings-live',config=d['config'])
   if await command('lovelace/config',url_path='intellithings-live')!=d['config']:raise RuntimeError('New dashboard read-back differs')
   if await command('lovelace/config',url_path='intellithings-dashboard')!=original:raise RuntimeError('Original dashboard changed concurrently; inspect before continuing')
   print('Installed and verified /intellithings-live/home; original dashboard unchanged.')
   print('Backup:',path)
asyncio.run(main())
"""
    subprocess.run(
        ["docker", "exec", "-i", "homeassistant", "python", "-c", script],
        input=json.dumps(
            {
                "base": base,
                "token": token,
                "resource_url": resource_url,
                "config": config,
            }
        ),
        text=True,
        check=True,
    )


if __name__ == "__main__":
    main()
