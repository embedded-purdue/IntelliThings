#!/usr/bin/env python3
"""Generate the demo-home C tables: gen_demo.py <demo_home.json> <out.c>

Run by the build (main/CMakeLists.txt). Validates the entities and the built-in scenarios and
stops the build with a clear message if anything is wrong, so a typo in the JSON never reaches
the board. Without <out.c> it only validates and prints a summary.

Each area becomes one MQTT topic (<prefix>/<area key>). Its payload lists the area's own
entities (device and household states) first, then the template's (sensor readings), in JSON
order, as in ai/docs/demo-device-inventory.md. Entities marked "internal" drive the fill rules
and show on the demo page but aren't published.

Each scenario's "expect" is the AI response a tester should look for; the admin page shows it
next to what the AI actually said. It's never published.

The built-in scenarios ("presets" in the JSON) are the factory library: the admin page can edit
them on the board (main/library.c), and "Reset library" brings these back.

The incidents are what a buzzer roll is made of (demo_roll in main/demo_home.c): 1 to 3 of them
on top of a normal home. Each one sets some values for the whole house ("set", with full keys)
and some for the rooms it hits: "first" for the room it starts in (one of "origin"), "next" for
the rooms it spreads to (from "spread_to"; "first" again when there's no "next"). A room only
takes the fields it has. A value is a number, [low, high] (random in between), true/false, an
option, or a list of options (one picked at random).
"""

import json
import sys

MAX_ENTITIES = 240  # DEMO_MAX_ENTITIES in main/demo_home.h (entity indexes are 8-bit)
MAX_SETS = 32  # DEMO_MAX_SETS
MAX_INCIDENTS = 32  # DEMO_MAX_INCIDENTS
MAX_EFFECTS = 40  # DEMO_MAX_EFFECTS (per incident)
MAX_AREAS = 16  # MAX_AREAS in main/demo_home.c (area masks are 16-bit)
MAX_NAME = 47  # DEMO_NAME_MAX (UTF-8 bytes)
MAX_EXPECT = 119  # DEMO_EXPECT_MAX (UTF-8 bytes)
MAX_SCENARIOS = 200  # LIB_MAX in main/library.c
TYPES = {"number": "DEMO_NUM", "bool": "DEMO_BOOL", "enum": "DEMO_ENUM"}
KINDS = {"device": "KIND_DEVICE", "sensor": "KIND_SENSOR", "context": "KIND_CONTEXT"}
FILLS = {"normal": "FILL_NORMAL", "presence": "FILL_PRESENCE", "light": "FILL_LIGHT",
         "lock": "FILL_LOCK", "car": "FILL_CAR", "off": "FILL_OFF", "blinds": "FILL_BLINDS",
         "occupants": "FILL_OCCUPANTS", "alarm": "FILL_ALARM", "rain": "FILL_RAIN", "uv": "FILL_UV",
         "power": "FILL_POWER", "time": "FILL_TIME"}
FILL_TYPES = {"blinds": "number", "occupants": "number", "rain": "number", "uv": "number",
              "power": "number", "time": "number", "presence": "bool", "light": "bool", "lock": "bool", "car": "enum",
              "alarm": "enum"}
FILL_NEEDS = {"rain": "outside.weather_condition", "uv": "outside.weather_condition"}
DERIVES = {None: "DERIVE_NONE", "pm1": "DERIVE_PM1", "pm10": "DERIVE_PM10", "lux": "DERIVE_LUX",
           "distance": "DERIVE_DISTANCE"}
NEEDS = {"pm1": "pm2_5_ugm3", "pm10": "pm2_5_ugm3", "lux": "light_on", "distance": "presence"}
REQUIRED = ("home.time_of_day", "home.anyone_home")
SCOPES = {"first": "EFF_FIRST", "next": "EFF_NEXT", "set": "EFF_SET"}
FLAG_DOORBELL = 1  # SCEN_DOORBELL in main/demo_home.h


class Bad(Exception):
    pass


def cstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def cfloat(x):
    return repr(float(x)) + "f"


def expand(doc):
    """Areas and entities in table order: each area's own entities, then its template's."""
    areas, entities = [], []
    for a in doc["areas"]:
        ents = [dict(e) for e in a.get("entities", [])]
        if "template" in a:
            ents += [dict(e) for e in doc["templates"][a["template"]]]
        for field, ov in a.get("override", {}).items():
            match = [e for e in ents if e["field"] == field]
            if not match:
                raise Bad(f"{a['key']}: override for unknown field {field}")
            match[0].update(ov)
        areas.append({"key": a["key"], "label": a["label"], "node_room": a.get("node_room", ""),
                      "sleep": bool(a.get("sleep_area", False))})
        for e in ents:
            e["area"] = len(areas) - 1
            e["key"] = a["key"] + "." + e["field"]
            e.setdefault("kind", "device")
            entities.append(e)
    return areas, entities


def check_entity(e):
    k = e["key"]
    t = e.get("type")
    if t not in TYPES:
        raise Bad(f"{k}: type must be one of {list(TYPES)}")
    if e["kind"] not in KINDS:
        raise Bad(f"{k}: kind must be one of {list(KINDS)}")
    fill = e.get("fill", "normal")
    if fill not in FILLS:
        raise Bad(f"{k}: fill must be one of {list(FILLS)}")
    derive = e.get("derive")
    if derive not in DERIVES:
        raise Bad(f"{k}: derive must be one of {[d for d in DERIVES if d]}")
    if t == "number":
        lo, hi = e["caps"]
        if not lo < hi:
            raise Bad(f"{k}: caps must be [low, high]")
        if derive is None:
            nlo, nhi = e["normal"]
            if not lo <= nlo <= nhi <= hi:
                raise Bad(f"{k}: normal range must sit inside the caps")
    elif derive:
        raise Bad(f"{k}: only numbers can be derived")
    if t == "bool":
        if len(e.get("labels", [])) != 2:
            raise Bad(f"{k}: a bool needs two labels [false, true]")
        if not 0 <= e.get("normal_p", 0.5) <= 1:
            raise Bad(f"{k}: normal_p must be 0..1")
    if t == "enum":
        opts = e.get("options", [])
        if not 2 <= len(opts) <= 16 or len(set(opts)) != len(opts):
            raise Bad(f"{k}: an enum needs 2..16 distinct options")
        if not set(e.get("normal", opts)) <= set(opts):
            raise Bad(f"{k}: normal options must be among the options")
    if t == "bool" and "normal" in e:
        if not e["normal"] or any(not isinstance(x, bool) for x in e["normal"]):
            raise Bad(f"{k}: a bool's normal must list true and/or false")
    want = FILL_TYPES.get(fill)
    if want and t != want:
        raise Bad(f"{k}: fill '{fill}' is for {want} values")


# Time-of-day bands for a clock time (minutes after midnight): demo_home.c tod_of().
def tod_of(minutes):
    m = int(minutes) % 1440
    if m >= 21 * 60 or m < 5 * 60:
        return "night"
    return "morning" if m < 12 * 60 else "afternoon" if m < 17 * 60 else "evening"


def encode_value(e, v, where):
    t = e["type"]
    if e.get("fill") == "time" and isinstance(v, str):  # "03:00"
        try:
            h, m = (int(x) for x in v.split(":"))
        except ValueError:
            raise Bad(f"{where}: {e['key']} must be \"HH:MM\"") from None
        if not (0 <= h < 24 and 0 <= m < 60):
            raise Bad(f"{where}: {e['key']} = {v} isn't a time")
        return float(h * 60 + m)
    if t == "number":
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise Bad(f"{where}: {e['key']} needs a number")
        lo, hi = e["caps"]
        if not lo <= v <= hi:
            raise Bad(f"{where}: {e['key']} = {v} is outside its caps {lo}..{hi}")
        return float(v)
    if t == "bool":
        if not isinstance(v, bool):
            raise Bad(f"{where}: {e['key']} needs true or false")
        return 1.0 if v else 0.0
    if v not in e["options"]:
        raise Bad(f"{where}: {e['key']} must be one of {e['options']}")
    return float(e["options"].index(v))


def effect_value(e, v, where):
    """(lo, hi, option mask) for one incident value."""
    t = e["type"]
    if t == "number":
        lo, hi = (v if isinstance(v, list) else [v, v])
        encode_value(e, lo, where)
        encode_value(e, hi, where)
        if lo > hi:
            raise Bad(f"{where}: {e['key']} range must be [low, high]")
        return float(lo), float(hi), 0
    if t == "bool":
        x = encode_value(e, v, where)
        return x, x, 0
    mask = 0
    for o in (v if isinstance(v, list) else [v]):
        mask |= 1 << int(encode_value(e, o, where))
    return 0.0, 0.0, mask


def incidents_c(incidents, areas, entities, index, groups):
    if len(incidents) > MAX_INCIDENTS:
        raise Bad(f"{len(incidents)} incidents; the firmware allows {MAX_INCIDENTS}")
    area_keys = [a["key"] for a in areas]
    out, keys, rows = [], set(), []
    for n, inc in enumerate(incidents):
        where = f"incident \"{inc.get('key')}\""
        if inc.get("key") in keys or not inc.get("key"):
            raise Bad(f"{where}: needs a unique key")
        keys.add(inc["key"])
        if inc.get("group") not in groups:
            raise Bad(f"{where}: group must be one of {groups}")
        if len(inc.get("label", "").encode("utf-8")) > 24:
            raise Bad(f"{where}: label over 24 bytes")
        if len(inc.get("expect", "").encode("utf-8")) > MAX_EXPECT:
            raise Bad(f"{where}: expect over {MAX_EXPECT} bytes")
        masks = []
        for f in ("origin", "spread_to"):
            m = 0
            for a in inc.get(f, []):
                if a not in area_keys:
                    raise Bad(f"{where}: unknown area {a} in {f}")
                m |= 1 << area_keys.index(a)
            masks.append(m)
        lo_r, hi_r = inc.get("rooms", [1, 1] if masks[0] else [0, 0])
        if not 0 <= lo_r <= hi_r <= 6 or (hi_r and not masks[0]):
            raise Bad(f"{where}: rooms must be [min, max] (0..6) with an origin list")
        effects = []
        for k, v in inc.get("set", {}).items():
            if k not in index:
                raise Bad(f"{where}: unknown entity {k}")
            lo, hi, m = effect_value(entities[index[k]], v, where)
            effects.append(("EFF_SET", index[k], "", lo, hi, m))
        for scope in ("first", "next"):
            for field, v in inc.get(scope, {}).items():
                cands = [a for a in inc.get("origin" if scope == "first" else "spread_to", [])]
                if scope == "first":
                    cands += inc.get("spread_to", []) if "next" not in inc else []
                ents = [index[f"{a}.{field}"] for a in cands if f"{a}.{field}" in index]
                if not ents:
                    raise Bad(f"{where}: no room in its lists has {field}")
                vals = {effect_value(entities[i], v, where) for i in ents}
                if len(vals) != 1:
                    raise Bad(f"{where}: {field} means different things in different rooms")
                lo, hi, m = vals.pop()
                effects.append((SCOPES[scope], -1, field, lo, hi, m))
        if len(effects) > MAX_EFFECTS:
            raise Bad(f"{where}: {len(effects)} values; at most {MAX_EFFECTS}")
        out.append(f"static const demo_effect_t EFF_{n}[] = {{" + ", ".join(
            f"{{{sc}, {e}, {cstr(fl)}, {cfloat(lo)}, {cfloat(hi)}, 0x{m:x}}}"
            for sc, e, fl, lo, hi, m in effects) + "};")
        rows.append(f"    {{{cstr(inc['key'])}, {cstr(inc['label'])}, {cstr(inc.get('expect', ''))}, "
                     f"{groups.index(inc['group'])}, 0x{masks[0]:x}, 0x{masks[1]:x}, {lo_r}, {hi_r}, "
                     f"EFF_{n}, {len(effects)}}},")
    out.append("const demo_incident_t DEMO_INCIDENTS[] = {")
    out += rows or ["    {0},"]
    out += ["};", f"const int DEMO_INCIDENT_COUNT = {len(incidents)};", ""]
    return out


def generate(doc):
    areas, entities = expand(doc)
    if len(entities) > MAX_ENTITIES:
        raise Bad(f"{len(entities)} entities; the firmware allows {MAX_ENTITIES}")
    keys = [e["key"] for e in entities]
    if len(set(keys)) != len(keys):
        raise Bad("duplicate entity keys")
    for r in REQUIRED:
        if r not in keys:
            raise Bad(f"the fill rules need {r}")
    for e in entities:
        check_entity(e)
        area = areas[e["area"]]["key"]
        need = NEEDS.get(e.get("derive"))
        if need and f"{area}.{need}" not in keys:
            raise Bad(f"{e['key']}: derive needs {need} in the same area")
        if e.get("fill") == "light" and f"{area}.presence" not in keys:
            raise Bad(f"{e['key']}: fill 'light' needs a presence entity in the same area")
        need = FILL_NEEDS.get(e.get("fill"))
        if need and need not in keys:
            raise Bad(f"{e['key']}: fill '{e['fill']}' needs {need}")
    if len(areas) > MAX_AREAS:
        raise Bad(f"{len(areas)} areas; the firmware allows {MAX_AREAS}")
    groups = [g["key"] for g in doc["groups"]]
    presets = doc["presets"]
    names = [p["name"] for p in presets]
    if len(set(names)) != len(names):
        raise Bad("duplicate preset names")
    if len(presets) > MAX_SCENARIOS:
        raise Bad(f"{len(presets)} presets; the library holds {MAX_SCENARIOS}")
    for p in presets:
        if len(p["name"].encode("utf-8")) > MAX_NAME:
            raise Bad(f"preset \"{p['name']}\": name over {MAX_NAME} bytes")
        if len(p["set"]) > MAX_SETS:
            raise Bad(f"preset \"{p['name']}\": {len(p['set'])} values; at most {MAX_SETS}")
        if not isinstance(p.get("expect", ""), str) or len(p.get("expect", "").encode("utf-8")) > MAX_EXPECT:
            raise Bad(f"preset \"{p['name']}\": expect must be text of at most {MAX_EXPECT} bytes")
        if not isinstance(p.get("doorbell", False), bool):
            raise Bad(f"preset \"{p['name']}\": doorbell must be true or false")
        t, tod = p["set"].get("home.time"), p["set"].get("home.time_of_day")
        if t is not None and tod is not None and "home.time" in keys:
            band = tod_of(encode_value(entities[keys.index("home.time")], t, p["name"]))
            if band != tod:
                raise Bad(f"preset \"{p['name']}\": time {t} is {band}, not {tod}")
    index = {k: i for i, k in enumerate(keys)}

    out = ["// Generated by tools/gen_demo.py from demo/demo_home.json. Do not edit.",
           '#include "demo_home.h"', ""]
    out.append("const demo_area_t DEMO_AREAS[] = {")
    for a in areas:
        out.append(f"    {{{cstr(a['key'])}, {cstr(a['label'])}, {cstr(a['node_room'])}, "
                   f"{'true' if a['sleep'] else 'false'}}},")
    out += ["};", f"const int DEMO_AREA_COUNT = {len(areas)};", ""]

    for i, e in enumerate(entities):
        opts = e.get("options") or e.get("labels")
        if opts:
            out.append(f"static const char *const OPT_{i}[] = {{{', '.join(cstr(o) for o in opts)}}};")
    out.append("")
    out.append("const demo_entity_t DEMO_ENTITIES[] = {")
    for i, e in enumerate(entities):
        t = e["type"]
        lo, hi = (e["caps"] if t == "number" else (0, len(e.get("options", [0, 1])) - 1))
        if t == "number":
            nlo, nhi = e.get("normal", e["caps"])
        elif t == "bool":
            nlo, nhi = e.get("normal_p", 0.5), 0
        else:
            nlo, nhi = 0, 0
        opts = e.get("options") or e.get("labels")
        nopts = len(opts) if opts else 0
        mask = 0
        if t == "enum":
            for o in e.get("normal", e["options"]):
                mask |= 1 << e["options"].index(o)
        elif t == "bool" and "normal" in e:
            for x in e["normal"]:
                mask |= 2 if x else 1
        out.append(
            f"    {{{cstr(e['key'])}, {cstr(e['field'])}, {cstr(e['label'])}, {cstr(e.get('unit', ''))}, "
            f"{e['area']}, {TYPES[t]}, {KINDS[e['kind']]}, {'true' if e.get('internal') else 'false'}, "
            f"{e.get('dec', 0)}, {FILLS[e.get('fill', 'normal')]}, "
            f"{DERIVES[e.get('derive')]}, {cfloat(lo)}, {cfloat(hi)}, {cfloat(nlo)}, {cfloat(nhi)}, "
            f"{'OPT_' + str(i) if opts else 'NULL'}, {nopts}, 0x{mask:x}}},")
    out += ["};", f"const int DEMO_ENTITY_COUNT = {len(entities)};", ""]

    out.append(f"const char *const DEMO_GROUPS[] = {{{', '.join(cstr(g) for g in groups)}}};")
    out.append("const char *const DEMO_GROUP_LABELS[] = {" +
               ", ".join(cstr(g["label"]) for g in doc["groups"]) + "};")
    out += [f"const int DEMO_GROUP_COUNT = {len(groups)};", ""]

    for i, p in enumerate(presets):
        where = f"preset {i + 1} \"{p['name']}\""
        if p.get("group") not in groups:
            raise Bad(f"{where}: group must be one of {groups}")
        sets = []
        for k, v in p["set"].items():
            if k not in index:
                raise Bad(f"{where}: unknown entity {k}")
            sets.append((index[k], encode_value(entities[index[k]], v, where)))
        out.append(f"static const demo_set_t SET_{i}[] = {{" +
                   ", ".join(f"{{{e}, {cfloat(v)}}}" for e, v in sets) + "};")
    out.append("const demo_builtin_t DEMO_BUILTIN[] = {")
    for i, p in enumerate(presets):
        flags = FLAG_DOORBELL if p.get("doorbell") else 0
        out.append(f"    {{{cstr(p['name'])}, {groups.index(p['group'])}, {flags}, "
                   f"{cstr(p.get('expect', ''))}, SET_{i}, {len(p['set'])}}},")
    out += ["};", f"const int DEMO_BUILTIN_COUNT = {len(presets)};", ""]
    out += incidents_c(doc.get("incidents", []), areas, entities, index, groups)
    per_group = ", ".join("%s: %d" % (g, sum(p["group"] == g for p in presets)) for g in groups)
    summary = (f"demo home: {len(areas)} areas, {len(entities)} entities, {len(presets)} scenarios "
               f"({per_group}), {len(doc.get('incidents', []))} incidents")
    return "\n".join(out), summary


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            doc = json.load(f)
        code, summary = generate(doc)
    except (Bad, KeyError, ValueError) as e:
        sys.exit(f"gen_demo.py: {sys.argv[1]}: {e}")
    if len(sys.argv) == 3:
        with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
    print(summary)


if __name__ == "__main__":
    main()
