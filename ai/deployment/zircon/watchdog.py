#!/usr/bin/env python3
"""Restart a running Zircon proxy after three failed session checks."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import urllib.request

CONTAINER = 'zircon-proxy'
URL = 'http://127.0.0.1:11200/proxy/load_proxy'


def session_healthy():
    try:
        with urllib.request.urlopen(URL, timeout=20) as response:
            body = json.load(response)
        return isinstance(body, dict) and body.get('status') == 'ok'
    except (OSError, ValueError):
        return False


def main():
    state_dir = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'zircon-watchdog'
    state_dir.mkdir(parents=True, exist_ok=True)
    state_file = state_dir / 'status.json'
    result = subprocess.run(['docker', 'inspect', CONTAINER], capture_output=True, text=True, timeout=15)
    if result.returncode:
        print('Container unavailable; leaving it unchanged.')
        return
    container = json.loads(result.stdout)[0]['State']
    # Respect intentional stops. Docker handles ordinary boot startup.
    if not container['Running']:
        state_file.unlink(missing_ok=True)
        return
    started = container['StartedAt']
    start_time = datetime.datetime.fromisoformat(started.replace('Z', '+00:00'))
    age = (datetime.datetime.now(datetime.timezone.utc) - start_time).total_seconds()
    if age < 120:
        return
    try:
        state = json.loads(state_file.read_text())
    except (FileNotFoundError, ValueError):
        state = {}
    failures = state.get('failures', 0) if state.get('started') == started else 0
    failures = 0 if session_healthy() else failures + 1
    state_file.write_text(json.dumps({'started': started, 'failures': failures}) + '\n')
    if failures >= 3:
        print('Session failed three consecutive checks; restarting zircon-proxy.', flush=True)
        subprocess.run(['docker', 'restart', '--time', '20', CONTAINER], check=True, timeout=60)
        state_file.unlink(missing_ok=True)
    elif failures:
        print(f'Session check failed ({failures}/3).')
    else:
        print('Zircon session healthy.')


if __name__ == '__main__':
    main()
