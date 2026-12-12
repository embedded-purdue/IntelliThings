"""A Python model of main/demo_home.c: the fill rules, scenarios and incident rolls.

Used by tools/page_dev_server.py (so the pages see realistic rolls without a board) and by
tests/roll_check.py (which simulates many rolls). It follows the C code rule for rule, but with
Python's random numbers, so the same seed doesn't give the same home as on the board. Keep it in
step when demo_home.c changes.
"""

import random

import gen_demo

TODS = ["morning", "afternoon", "evening", "night"]
WATTS = {"light_on": 60, "front_door_light_on": 40, "patio_light_on": 40, "fan_on": 50, "exhaust_fan_on": 30,
         "ac_mode": 1500, "tv_on": 150, "oven_on": 2400, "stove_on": 1800, "microwave_on": 1100,
         "dryer_on": 3000, "washer_on": 500, "space_heater_on": 1500, "humidifier_on": 40,
         "purifier_on": 50, "vacuum_state": 60, "sprinkler_on": 20, "fridge_door_open": 150}


class Home:
    def __init__(self, doc):
        self.doc = doc
        self.areas, self.entities = gen_demo.expand(doc)
        self.index = {e["key"]: i for i, e in enumerate(self.entities)}
        self.groups = [g["key"] for g in doc["groups"]]
        self.incidents = doc.get("incidents", [])
        self.tod = self.index["home.time_of_day"]
        self.anyone = self.index["home.anyone_home"]
        self.weather = self.index.get("outside.weather_condition", -1)
        self.outage = self.index.get("home.power_outage", -1)
        self.time = self.index.get("home.time", -1)
        self.area_keys = [a["key"] for a in self.areas]

    # -- helpers
    def find(self, area, field):
        return self.index.get(f"{self.area_keys[area]}.{field}", -1)

    def caps(self, e):
        d = self.entities[e]
        return d["caps"] if d["type"] == "number" else (0, len(d.get("options", [0, 1])) - 1)

    def tidy(self, e, v):
        d = self.entities[e]
        if d["type"] == "number":
            v = round(v, d.get("dec", 0))
        lo, hi = self.caps(e)
        return min(max(v, lo), hi)

    def is_normal(self, e, v):
        d = self.entities[e]
        if d["type"] == "number":
            return bool(d.get("derive")) or d["normal"][0] <= v <= d["normal"][1]
        if d["type"] == "enum":
            return d["options"][int(v)] in d.get("normal", d["options"])
        return (bool(v) in d["normal"]) if "normal" in d else True

    def pass_of(self, e):
        d = self.entities[e]
        if e in (self.tod, self.anyone, self.time):
            return 0
        if d.get("derive") or d.get("fill") == "power":
            return 3
        return 1 if (d.get("fill") == "presence" or e == self.weather) else 2

    def weather_name(self, v):
        return self.entities[self.weather]["options"][int(v[self.weather])] if self.weather >= 0 else ""

    # -- fill and derive rules (demo_home.c fill_value / derive)
    def fill(self, e, v, r):
        d = self.entities[e]
        a = self.areas[d["area"]]
        anyone = v[self.anyone] >= 0.5
        tod = int(v[self.tod])
        fill = d.get("fill", "normal")
        out = self.outage >= 0 and v[self.outage] >= 0.5
        if fill == "presence":
            if not anyone:
                return 0
            if tod == 3:
                return int(r.random() < (0.9 if a["sleep"] else 0.05))
            return int(r.random() < d.get("normal_p", 0.5))
        if fill == "light":
            pe = self.find(d["area"], "presence")
            if pe < 0 or v[pe] < 0.5 or out:
                return 0
            return {3: 0 if a["sleep"] else 1, 2: 1, 0: int(r.random() < 0.5)}.get(tod, int(r.random() < 0.2))
        if fill == "lock":
            return 1 if (not anyone or tod == 3) else int(r.random() < 0.5)
        if fill == "car":
            return 0 if not anyone else (1 if r.random() < 0.8 else 0)
        if fill == "off":
            return 0
        if fill == "occupants":
            if not anyone:
                return 0
            n = sum(1 for i in range(len(self.areas)) if self.find(i, "presence") >= 0 and v[self.find(i, "presence")] >= 0.5)
            return self.tidy(e, (n or 1) + r.randrange(2))
        if fill == "alarm":
            return 2 if not anyone else (1 if tod == 3 else 0)
        if fill == "rain":
            w = self.weather_name(v)
            rng = {"rain": (1, 8), "thunderstorm": (10, 40), "hail": (5, 20), "snow": (1, 5)}.get(w)
            return self.tidy(e, r.uniform(*rng)) if rng else 0
        if fill == "uv":
            if tod in (2, 3):
                return 0
            uv = r.uniform(1, 3) if tod == 0 else r.uniform(3, 8)
            w = self.weather_name(v)
            uv *= 0.6 if w == "cloudy" else (1 if w in ("clear", "windy") else 0.3)
            return self.tidy(e, uv)
        if fill == "time":  # 5-minute steps inside the time of day (demo_home.c time_in)
            start, length = [(300, 420), (720, 300), (1020, 240), (1260, 480)][tod]
            return (start + 5 * r.randrange(length // 5)) % 1440
        if fill == "power":
            if out:
                return 0
            w = r.uniform(200, 350)
            for i, x in enumerate(self.entities):
                if x.get("kind", "device") == "device" and x["field"] in WATTS and \
                        (v[i] >= 1 if x["type"] == "enum" else v[i] >= 0.5):
                    w += WATTS[x["field"]]
            return self.tidy(e, w)
        if fill == "blinds":
            return 0 if tod == 3 else 10 * int(r.uniform(0, 3.99) if tod == 2 else r.uniform(5, 10.99))
        if d["type"] == "number":
            return self.tidy(e, r.uniform(*d["normal"]))
        if d["type"] == "bool":
            return int(r.random() < d.get("normal_p", 0.5))
        return d["options"].index(r.choice(d.get("normal", d["options"])))

    def derive(self, e, v, r):
        d = self.entities[e]
        kind, area = d["derive"], d["area"]
        pm = self.find(area, "pm2_5_ugm3")
        if kind == "pm1":
            return self.tidy(e, v[pm] * 0.65)
        if kind == "pm10":
            return self.tidy(e, v[pm] * 1.4)
        if kind == "lux":
            light = self.find(area, "light_on")
            if light >= 0 and v[light] >= 0.5:
                return self.tidy(e, r.uniform(250, 600))
            return self.tidy(e, r.uniform(*[(100, 500), (200, 800), (5, 60), (0, 3)][int(v[self.tod])]))
        pres = self.find(area, "presence")
        return self.tidy(e, r.uniform(300, 900) if v[pres] >= 0.5 else r.uniform(1000, 1200))

    def fill_rest(self, v, fixed, r):
        if self.time >= 0 and self.time in fixed:  # a set time decides the time of day
            v[self.tod] = TODS.index(gen_demo.tod_of(v[self.time]))
            fixed.add(self.tod)
        for p in range(4):
            for e, d in enumerate(self.entities):
                if e not in fixed and self.pass_of(e) == p:
                    v[e] = self.derive(e, v, r) if d.get("derive") else self.fill(e, v, r)
        return v

    def encode(self, e, x):
        d = self.entities[e]
        if d.get("fill") == "time" and isinstance(x, str):  # "03:00"
            return gen_demo.encode_value(d, x, d["key"])
        if d["type"] == "enum":
            return d["options"].index(x)
        return int(x) if d["type"] == "bool" else x

    def scenario(self, preset):
        r = random.Random(preset["name"])
        v = [0] * len(self.entities)
        fixed = set()
        for k, x in preset["set"].items():
            e = self.index[k]
            v[e] = self.tidy(e, self.encode(e, x))
            fixed.add(e)
        return self.fill_rest(v, fixed, r)

    # -- incident rolls (demo_home.c demo_roll)
    def effect(self, e, x, r):
        d = self.entities[e]
        if d["type"] == "enum":
            return d["options"].index(r.choice(x if isinstance(x, list) else [x]))
        if d["type"] == "bool":
            return int(x)
        lo, hi = x if isinstance(x, list) else (x, x)
        return self.tidy(e, r.uniform(lo, hi) if lo != hi else lo)

    def compatible(self, inc, v, fixed):
        for k, x in inc.get("set", {}).items():
            e = self.index[k]
            if e not in fixed:
                continue
            d = self.entities[e]
            if d["type"] == "bool" and v[e] != int(x):
                return False
            if d["type"] == "enum" and d["options"][int(v[e])] not in (x if isinstance(x, list) else [x]):
                return False
        return True

    # -- random rolls (demo_home.c wild_value / wild_ok)
    def wild_ok(self, e):
        d = self.entities[e]
        return (d.get("kind") != "context" and e != self.anyone and not d.get("derive")
                and d.get("fill") not in ("presence", "power", "occupants", "time"))

    def wild_value(self, e, r):
        d = self.entities[e]
        if d["type"] == "number":
            lo, hi = d["caps"]
            nlo, nhi = d["normal"]
            below, above = nlo - lo, hi - nhi
            if below <= 0 and above <= 0:
                return self.tidy(e, r.uniform(nlo, nhi))
            high = above > 0 and (below <= 0 or r.random() < 0.7)
            u = r.random()
            u = 0.1 + 0.9 * u * u ** 0.5
            return self.tidy(e, nhi + above * u if high else nlo - below * u)
        if d["type"] == "bool":
            if d.get("normal") in ([False], [True]):
                return 0 if d["normal"] == [True] else 1
            return int(r.random() < 0.5)
        bad = [o for o in d["options"] if o not in d.get("normal", d["options"])]
        return d["options"].index(r.choice(bad or d["options"]))

    def roll(self, r, extra_pct=30, mode="random"):
        v = [0] * len(self.entities)
        if mode == "random":
            self.fill_rest(v, set(), r)
            wild = {e for e in range(len(self.entities)) if self.wild_ok(e) and r.random() * 100 < extra_pct}
            for e in wild:
                v[e] = self.wild_value(e, r)
            rain = self.index.get("outside.rain_rate_mmh", -1)
            if self.weather >= 0 and rain in wild and v[rain] > 0 and \
                    self.weather_name(v) in ("clear", "cloudy", "fog", "windy"):
                opts = self.entities[self.weather]["options"]
                v[self.weather] = opts.index("thunderstorm" if v[rain] > 30 else "rain")
            outage = self.outage >= 0 and v[self.outage]
            for e, d in enumerate(self.entities):
                if outage and d.get("kind", "device") == "device" and d["field"] in WATTS:
                    v[e] = 0
                elif e not in wild and d.get("fill") in ("rain", "uv", "light"):
                    v[e] = self.fill(e, v, r)
            for e, d in enumerate(self.entities):
                if d.get("derive"):
                    v[e] = self.derive(e, v, r)
                elif d.get("fill") == "power":
                    v[e] = self.fill(e, v, r)
            return v, {"name": "Random roll", "expect": "", "group": None, "incidents": [], "rooms": {}}
        if mode == "chaos":
            for p in range(4):
                for e, d in enumerate(self.entities):
                    if self.pass_of(e) == p:
                        if d.get("derive"):
                            v[e] = self.derive(e, v, r)
                        elif d["type"] == "number":
                            v[e] = self.tidy(e, r.uniform(*d["caps"]))
                        elif d["type"] == "bool":
                            v[e] = int(r.random() < 0.5)
                        else:
                            v[e] = r.randrange(len(d["options"]))
            if self.time >= 0:
                v[self.tod] = TODS.index(gen_demo.tod_of(v[self.time]))
            return v, {"name": "Chaos roll", "expect": "", "group": None, "incidents": []}
        want = 1
        if r.random() * 100 < extra_pct:
            want += 1
            if r.random() * 200 < extra_pct:
                want += 1
        fixed, used, chosen, names = set(), set(), [], []
        info = {"expect": "", "group": None, "incidents": [], "rooms": {}}
        for _ in range(24):
            if len(chosen) >= want:
                break
            inc = r.choice(self.incidents)
            if inc["key"] in chosen or not self.compatible(inc, v, fixed):
                continue
            chosen.append(inc["key"])
            rooms = []
            if inc.get("rooms", [0, 0])[1] and inc.get("origin"):
                origin = [a for a in inc["origin"] if a not in used] or inc["origin"]
                rooms.append(r.choice(origin))
                lo, hi = inc["rooms"]
                k = r.randint(lo, hi)
                while len(rooms) < k:
                    cand = [a for a in inc.get("spread_to", []) if a not in used and a not in rooms]
                    if not cand:
                        break
                    rooms.append(r.choice(cand))
            for k, x in inc.get("set", {}).items():
                e = self.index[k]
                if e not in fixed:  # an earlier incident's value stays
                    v[e] = self.effect(e, x, r)
                    fixed.add(e)
            has_next = "next" in inc
            for i, a in enumerate(rooms):
                eff = inc["first"] if (i == 0 or not has_next) else inc["next"]
                for field, x in eff.items():
                    e = self.index.get(f"{a}.{field}", -1)
                    if e >= 0:
                        v[e] = self.effect(e, x, r)
                        fixed.add(e)
            used.update(rooms)
            labels = {a["key"]: a["label"] for a in self.areas}
            if not names:  # rooms only for the first incident, whole parts that fit
                part = inc["label"]
                for i, a in enumerate(rooms):
                    more = (", " if i else ": ") + labels[a]
                    if len((part + more).encode()) > gen_demo.MAX_NAME:
                        break
                    part += more
                names.append(part)
            elif len((" + ".join(names) + " + " + inc["label"]).encode()) <= gen_demo.MAX_NAME:
                names.append(inc["label"])
            info["incidents"].append(inc["key"])
            info["rooms"][inc["key"]] = rooms
            if len(chosen) == 1:
                info["expect"], info["group"] = inc.get("expect", ""), inc["group"]
        if self.outage >= 0 and self.outage in fixed and v[self.outage]:
            for e, d in enumerate(self.entities):  # no power, nothing runs
                if d.get("kind", "device") == "device" and d["field"] in WATTS:
                    v[e] = 0
                    fixed.add(e)
        info["name"] = " + ".join(names)
        return self.fill_rest(v, fixed, r), info
