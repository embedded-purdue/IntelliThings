"""Checks the scenario library and the buzzer rolls without a board: roll_check.py [rolls]

Uses tools/demo_model.py (the Python model of main/demo_home.c). Reports how dramatic the rolls
are, compared with the old roll (each value 15 % likely to go anywhere within its caps), checks
every roll and scenario for contradictions, and fails (exit 1) on any problem.
"""

import json
import random
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
import demo_model  # noqa: E402
import gen_demo  # noqa: E402

# A reading that should make the AI act, not just a value a bit outside normal.
SEVERE = {"temperature_c": (12, 33), "co_ppm": (None, 30), "co2_ppm": (None, 2000), "pm2_5_ugm3": (None, 100),
          "voc_index": (None, 350), "humidity_pct": (20, 85)}
SEVERE_ON = {"smoke_detected", "water_leak", "power_outage"}


def severe(home, v):
    """Human-readable list of the severe things in a home."""
    out = []
    g = lambda k: v[home.index[k]] if k in home.index else 0  # noqa: E731
    away, night = not g("home.anyone_home"), g("home.time_of_day") == 3
    for i, a in enumerate(home.areas):
        p = home.find(i, "presence")
        if p >= 0 and v[p] and away:
            out.append(f"{a['key']}: someone inside while away")
        for f in ("oven_on", "stove_on", "space_heater_on", "dryer_on"):
            x = home.find(i, f)
            if x >= 0 and v[x] and (away or night):
                out.append(f"{a['key']} {f} unattended")
    if g("outside.yard_motion") and night:
        out.append("yard motion at night")
    for e, d in enumerate(home.entities):
        area, f, x = home.areas[d["area"]]["key"], d["field"], v[e]
        if area == "outside":
            if f == "weather_alert" and x:
                out.append(f"alert {d['options'][x]}")
            continue
        if f in SEVERE_ON and x:
            out.append(f"{area} {f}")
        elif f == "security_alarm" and d["options"][x] == "triggered":
            out.append("alarm triggered")
        elif f in SEVERE and area != "garage":
            lo, hi = SEVERE[f]
            if (lo is not None and x < lo) or (hi is not None and x > hi):
                out.append(f"{area} {f} {x}")
        elif f == "co_ppm" and x > 30:
            out.append(f"{area} co {x}")
    return out


def contradictions(home, v, info=None):
    g = lambda k: v[home.index[k]]  # noqa: E731
    out = []
    away = not g("home.anyone_home")
    intruder = info is not None and any(k in ("break_in", "intruder_away") for k in info["incidents"])
    for i, a in enumerate(home.areas):
        p = home.find(i, "presence")
        if p >= 0 and v[p] and away and not intruder and info is not None:
            out.append(f"{a['key']}: someone present while nobody is home")
        light = home.find(i, "light_on")
        if light >= 0 and v[light] and g("home.power_outage"):
            out.append(f"{a['key']}: light on during a power outage")
    cond = home.entities[home.index["outside.weather_condition"]]["options"][g("outside.weather_condition")]
    if cond in ("clear", "cloudy", "fog", "windy") and g("outside.rain_rate_mmh") > 0:
        out.append(f"rain {g('outside.rain_rate_mmh')} mm/h with weather {cond}")
    if g("home.power_outage") and g("home.power_usage_w") > 0:
        out.append("power use during an outage")
    if "home.time" in home.index:
        tod = demo_model.TODS[g("home.time_of_day")]
        if gen_demo.tod_of(g("home.time")) != tod:
            out.append(f"time {g('home.time') // 60:02d}:{g('home.time') % 60:02d} doesn't match {tod}")
    if g("home.occupants") == 0 and not away:
        out.append("anyone home but 0 people")
    return out


def old_roll(home, r, pct=15):
    v = [0] * len(home.entities)
    for p in range(4):
        for e, d in enumerate(home.entities):
            if home.pass_of(e) != p:
                continue
            if d.get("derive"):
                v[e] = home.derive(e, v, r)
            elif r.random() * 100 < pct:
                v[e] = (home.tidy(e, r.uniform(*d["caps"])) if d["type"] == "number" else
                        int(r.random() < .5) if d["type"] == "bool" else r.randrange(len(d["options"])))
            else:
                v[e] = home.fill(e, v, r)
    return v


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
    doc = json.load(open(HERE.parent / "demo" / "demo_home.json", encoding="utf-8"))
    gen_demo.generate(doc)  # same validation as the build
    home = demo_model.Home(doc)
    # The library as it was before v1.4.0 (git HEAD), for the old roll's numbers.
    try:
        old_doc = json.loads(subprocess.run(["git", "show", "HEAD:./demo/demo_home.json"], cwd=HERE.parent,
                                            capture_output=True, check=True).stdout.decode("utf-8"))
        old_home = demo_model.Home(old_doc)
    except (subprocess.CalledProcessError, OSError, KeyError):
        old_home = None
    r = random.Random(7)
    problems = []

    sev, rooms, names, kinds, empty, abnormal = [], [], Counter(), Counter(), 0, []
    for i in range(n):
        v, info = home.roll(r, 35, "incident")
        s = severe(home, v)
        sev.append(len(s))
        empty += not s
        abnormal.append(sum(not home.is_normal(e, x) for e, x in enumerate(v)))
        rooms.append(sum(len(x) for x in info["rooms"].values()))
        names[len(info["incidents"])] += 1
        kinds.update(info["incidents"])
        if len(info["name"].encode()) > gen_demo.MAX_NAME:
            problems.append(f"roll {i}: name too long: {info['name']}")
        for c in contradictions(home, v, info):
            problems.append(f"roll {i} ({info['name']}): {c}")
    old = [len(severe(old_home, old_roll(old_home, r))) for _ in range(n)] if old_home else [0]

    print(f"{n} incident rolls:")
    print(f"  with at least one severe reading: {100 * (n - empty) / n:.1f} %  (old roll: "
          f"{100 * sum(1 for x in old if x) / n:.1f} %)")
    print(f"  severe readings per roll: {sum(sev) / n:.1f}  (old roll: {sum(old) / n:.1f})")
    print(f"  values outside normal per roll: {sum(abnormal) / n:.1f}")
    print(f"  rooms hit per roll: {sum(rooms) / n:.1f}; incidents per roll: "
          + ", ".join(f"{k}: {100 * c / n:.0f} %" for k, c in sorted(names.items())))
    print("  incidents: " + ", ".join(f"{k} {c}" for k, c in kinds.most_common()))
    print("  examples: " + " | ".join(home.roll(random.Random(s), 35, "incident")[1]["name"] for s in range(6)))

    # Random rolls (the default): how much is out of normal and how much needs action.
    sev, ab, rooms_hit, none = [], [], [], 0
    for i in range(n):
        v, info = home.roll(r, 30, "random")
        s = severe(home, v)
        sev.append(len(s))
        none += not s
        ab.append(sum(not home.is_normal(e, x) for e, x in enumerate(v)))
        rooms_hit.append(len({x.split()[0].rstrip(":") for x in s}))
        for c in contradictions(home, v):
            problems.append(f"random roll {i}: {c}")
    print(f"{n} random rolls (30 %):")
    print(f"  with at least one severe reading: {100 * (n - none) / n:.1f} %; severe readings per roll: "
          f"{sum(sev) / n:.1f}; values outside normal: {sum(ab) / n:.1f}; areas with a severe reading: "
          f"{sum(rooms_hit) / n:.1f}")

    print(f"{len(doc['presets'])} scenarios:")
    for p in doc["presets"]:
        v = home.scenario(p)
        s = severe(home, v)
        ab = sum(not home.is_normal(e, x) for e, x in enumerate(v))
        if p["group"] == "normal" and s:
            problems.append(f"normal scenario \"{p['name']}\" has severe readings: {s}")
        if p["group"] != "normal" and not ab:
            problems.append(f"scenario \"{p['name']}\" shows nothing outside normal")
        for c in contradictions(home, v):
            problems.append(f"scenario \"{p['name']}\": {c}")
    dramatic = [p for p in doc["presets"] if severe(home, home.scenario(p))]
    multi = [p for p in doc["presets"]
             if len({k.split(".")[0] for k in p["set"]} - {"home", "outside"}) >= 2]
    print(f"  with a severe reading: {len(dramatic)}; touching 2+ rooms: {len(multi)}")

    if problems:
        print(f"\n{len(problems)} problem(s):")
        for x in problems[:40]:
            print("  " + x)
        sys.exit(1)
    print("\nno problems")


if __name__ == "__main__":
    main()
