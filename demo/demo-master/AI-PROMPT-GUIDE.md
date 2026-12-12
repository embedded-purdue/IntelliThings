# Writing the AI prompt for demo mode

*For whoever writes the agent's prompt (`ai/prompts/home_status.txt`, owned by @ProgrammingJohn) ·
demo master v1.5.x · from @spicybutter*

The demo master's scenarios are written by people, with a story in mind ("a kitchen fire is
spreading to the living room"). The agent only sees the readings. This guide gives the prompt
writer what the agent needs to read that story back out of the data and react the way a
visitor expects. It covers:

- what the demo data means;
- the limits that count as dangerous;
- which issue wins when several happen at once;
- what a good answer looks like for each kind of scenario;
- a draft prompt addendum to start from.

Related: [`AI-TEAM-NOTES.md`](AI-TEAM-NOTES.md) (topics and fields), [`README.md`](README.md)
(how scenarios and rolls are built), [`demo/demo_home.json`](demo/demo_home.json) (every
scenario and its expected response).

## 1. Why the current prompt isn't enough for the demo

`home_status.txt` is written for a real, mostly calm home with a few sensors, and that's right
for the live nodes. Several of its rules work against the demo:

| Current rule | Problem in the demo | What the demo needs |
|---|---|---|
| "Keep comfort judgments qualified and do not present assumed thresholds as configured facts" | The agent hedges on a fire ("temperature may be elevated") | **Give it configured danger limits** ([section 4](#4-limits-to-give-the-agent)) so it can say "dangerous" plainly |
| "Do not invent problems, causes, or safety guarantees" | Good, but the agent also avoids naming the obvious event | Allow it to **name the event the readings point to** (smoke + 78 °C + CO = fire) without claiming certainty about the cause |
| "Include a number only when essential" | Fine | Keep it. One number is often what makes the room message hit ("CO 320 ppm, get out") |
| "Interpret the room's condition" with calm examples | No examples of urgent wording | Add **urgent examples** ([section 7](#7-what-a-good-answer-looks-like)) |
| Nothing about priority | With 8 rooms and 3 issues, the summary lists everything | A **priority order** ([section 5](#5-priority-when-several-things-happen)) |
| Nothing about time, weather, people, alarms | Those fields are new | **How to read them** ([section 3](#3-what-the-data-means)) |

The draft addendum in [section 9](#9-draft-prompt-addendum-for-demo-mode) covers all of these.
Load it only in demo mode, so the live nodes keep today's calm prompt.

## 2. What the agent receives in demo mode

- **Rooms:** home (household), outside (weather and yard), master bedroom, second bedroom,
  kitchen, living room, bathroom, garage, office, laundry. They reach the agent as Home
  Assistant entities, once HA has them (see `AI-TEAM-NOTES.md`). Name and place the entities so
  the model reads them easily:
  - put each one in its HA area;
  - use plain names: "Kitchen smoke detector", "Garage carbon monoxide", "Outside weather
    alert";
  - use the right device class (smoke, carbon monoxide, moisture…).
- **The scenario's time:** `intellithings/demo/clock` gives `time` (e.g. `03:00`) and
  `time_of_day`. **That's the time in the story, not the real time at the booth**: the prompt
  must tell the agent to use it.
- **A trigger:** `intellithings/demo/home/updated` after every new set of values. Its `name`
  (the scenario's title) **must not** go into the prompt: the agent has to work it out from the
  readings, or the demo proves nothing.
- **What changes and when:** a new home every 30 s, or when a visitor presses the buzzer (at
  least ~16 s apart). Every snapshot is a complete, consistent home. Treat it as a new situation,
  not a trend.
- **Units:** metric in the data (°C, km/h, mm/h). Visitors read °F on the demo page. Either is
  fine in messages; the room messages on the US booth are easier to read in °F.

## 3. What the data means

Things the model can get wrong without help:

| Field | Meaning |
|---|---|
| `smoke_detected` | A smoke alarm in that room. `true` is an emergency on its own |
| `co_ppm` | Carbon monoxide (not CO₂). Odourless and deadly; any reading over 30 is dangerous |
| `co2_ppm` | CO₂: stale air from people breathing, not poisoning at these levels, but over 2000 people get drowsy and should ventilate |
| `voc_index` | Sensirion VOC index (100 = normal). Fumes from paint, cleaning products, cooking, burning |
| `noise_db` | Sound level. Over 90 dB indoors: an alarm, breaking glass, a party |
| `water_leak` | Water on the floor in that room |
| `presence` | Someone is in that room right now |
| `anyone_home` / `occupants` | Whether anybody is home, and how many people |
| `power_outage` | `true` = **the power is out**, so powered devices can't help |
| `front_door_locked`, `back_door_locked` | `true` = locked |
| `security_alarm` | `triggered` means the alarm went off; `armed_away` = everyone's out |
| `water_main_open` | The main valve; open is normal. A leak with the valve open keeps flowing |
| `weather_alert` | An official alert (tornado warning, flood warning…). Takes priority over the weather condition |
| `pressure_hpa` | Low (under ~985) means a strong storm |
| `ac_target_temperature_c`, `humidifier_target_humidity_pct` | Settings, not readings |
| `lux`, `distance_mm`, `pm1_0_ugm3`, `pm10_ugm3` | Follow other values; rarely worth mentioning |

Combinations that tell a story:

| Readings together | What it is |
|---|---|
| Smoke + temperature ≥ 50 °C + PM2.5 ≥ 200 + CO | **Fire** in that room; rooms with smoke and less heat are where it's spreading |
| Smoke + PM2.5 high, temperature normal, oven or stove on, someone there | **Burnt cooking**, no fire |
| CO high + car `running` + garage door closed | **Car exhaust**, CO spreading into the house |
| CO high + fireplace on | **Blocked chimney** |
| CO high + power outage + garage | **Generator** running indoors |
| Weather alert + windows open + humid rooms | **Storm coming in** through the windows |
| Water leak + humidity ≥ 88 % | **Leak or flood** in that room |
| Alarm triggered + noise ≥ 95 dB + presence + window open | **Break-in** |
| Presence + nobody home | **Someone inside** who shouldn't be |
| Power outage + cold rooms + snow outside | Dangerous cold, **no heating** |
| Lights, oven, AC on + nobody home | **Energy waste** (and a hazard for the oven or space heater) |

## 4. Limits to give the agent

These are the demo master's own limits: the **normal** column is what the demo page shows in
the normal color, **danger** is what turns red. Giving them to the agent as configured facts
lets it speak plainly. The full set is in `demo_home.json` (`normal`) and the demo page
(`DANGER`).

| Reading | Normal | Act on it | Danger |
|---|---|---|---|
| Indoor temperature | ~20–24 °C (68–75 °F) | over 28 °C or under 16 °C | **≥ 35 °C (95 °F) or ≤ 10 °C (50 °F)**; ≥ 50 °C with smoke = fire |
| Garage temperature | 8–25 °C | | ≥ 45 °C or ≤ −10 °C |
| Carbon monoxide `co_ppm` | 0–9 | 10–30 | **> 30**; > 100 get everyone out |
| CO₂ `co2_ppm` | 450–900 | 1000–2000 | **> 2000** |
| PM2.5 | 2–12 µg/m³ | 35–100 | **> 100** |
| VOC index | 80–150 | 250–350 | **> 350** |
| Humidity | 35–55 % (bathroom 40–65) | over 70 or under 25 | **≥ 88** (water) or < 20 |
| Noise | 25–60 dB | 75–90 | **> 90** |
| Power use | 100–3000 W | | > 6000 W |
| People home | 0–6 | | > 15 (crowd: CO₂ will rise) |
| Outside wind / gusts | ≤ 30 / ≤ 50 km/h | | > 60 / > 90 km/h |
| Outside rain | ≤ 10 mm/h | | > 30 mm/h |
| Outside air quality | AQI ≤ 60 | 100–150 | **AQI > 150** |
| Outside pressure | 1003–1028 hPa | | < 975 |
| Outside temperature | 5–30 °C | | > 38 or < −15 °C |
| Booleans | smoke, leak, outage, alarm `triggered`, fridge door open, gate open, yard motion = abnormal when true | | smoke, leak, alarm triggered: always danger |

## 5. Priority when several things happen

A roll can stack up to three incidents, and a fire touches three or four rooms. The summary has
255 characters, so it must **lead with the worst thing** and mention at most two others.

1. **Fire or smoke** (`smoke_detected`, extreme heat)
2. **Carbon monoxide** over 30 ppm
3. **Tornado warning**, or a severe weather alert while windows are open or people are asleep
4. **Break-in or intruder** (alarm triggered, someone inside while nobody is home)
5. **Water**: leaks, flooding, burst pipes
6. **Dangerous heat or cold** with people present (worse at night, or with an outage)
7. **Bad air**: CO₂ > 2000, VOC > 350, PM2.5 > 100, wildfire smoke coming in
8. **Security loose ends**: doors unlocked while away or at night, garage door or gate open,
   prowler
9. **Devices left on** that are a hazard (oven, stove, space heater, dryer with nobody there)
10. **Energy waste and comfort**

Things that raise urgency within the same level:

- **People:** someone is present, it's night (asleep), or there are many occupants.
- **Nobody home:** the message is for the owner on their phone ("alert the owner"), not for
  people in the room.
- **Power outage:** fixes that need power won't work; say what people can do.
- **Weather:** open windows matter during storms, wildfire smoke or deep cold.

## 6. Using the scenario's time

- **Night (21:00–04:59):** assume people in bedrooms are asleep. The message is "wake
  everyone", and lights or noise matter more.
- **Away** (`anyone_home` false): talk to the owner ("alert the owner", "call 911"), not to
  people in the room.
- **Use the scenario time, never the real time.** It may be 3 am in the scenario during a
  2 pm demo. Don't state the time unless it matters ("at 3 am with everyone asleep").

## 7. What a good answer looks like

Room messages: **≤ 60 characters**, about 3–8 words, most important first. Summary: **≤ 255
characters**, worst issue first, with what people should do.

| Group | Room message, the room with the problem | Room message, a calm room | Summary |
|---|---|---|---|
| Fire | "FIRE: 78 °C, smoke. Get out now" | "Smoke reaching here. Leave now" (if smoke) / "Clear here; fire in kitchen" | "Fire in the kitchen spreading to the living room. Everyone get out now and call 911. Don't open windows or use fans." |
| Carbon monoxide | "CO 380 ppm! Get out, open doors" | "CO rising here, 40 ppm. Leave" | "Carbon monoxide from the car running in the closed garage, spreading to the laundry. Open the garage door, get everyone out, call 911." |
| Storm / tornado | "Window open in a storm, close it" | "Stay away from windows" | "Tornado warning with the family asleep: wake everyone and move to an inside room now." |
| Water | "Water leak! Shut off the water main" | "Dry" | "Burst pipe in the laundry with nobody home: shut off the water main and tell the owner." |
| Security | "Intruder here. Stay away, call 911" | "Locked, quiet" | "Break-in: the alarm went off and someone is in the living room. Call 911 and stay in the bedroom." |
| Heat / cold | "36 °C and rising. Cooling on" (only after a successful call) / "Dangerously hot, 97 °F" | "Comfortable" | "Heat advisory and the house is 36–38 °C with someone home. Turned cooling on; check on them." |
| Air | "CO₂ 3600 ppm. Open a window" | "Air fine here" | "CO₂ is very high with 22 people in the living room and kitchen: open windows and turn the fans on." |
| Energy | "Oven on, nobody here. Turn off" | "Off, empty" | "Nobody is home and the lights, TV, oven and AC are on. Turn them off." |
| Normal | "Comfortable, air good" | | "All calm: nothing needs doing." |

**Every scenario's own expected response** is in `demo_home.json` (`expect`) and on the admin
page's *Now playing* card next to what the agent actually said, so the prompt can be tuned
scenario by scenario.

Style rules for the demo:

- **Urgent things sound urgent:** short, imperative, an exclamation or capitals for the one
  word that matters (FIRE, CO). Calm rooms stay calm.
- **Rooms near the problem** should say so ("Smoke reaching here", "Fire in the kitchen"), so
  each node's screen tells its own part of the story.
- **No hedging in an emergency.** "Get out now", not "consider leaving if appropriate".
- **Don't say the data is simulated, a demo, a scenario or a test,** and never quote the
  scenario's name. Talk about the home as if it's real.
- Don't list sensor values like a dashboard; one key number at most.

## 8. Actions

The agent can make **one call per cycle**, and today the only allowlisted action is **Turn
Cooling On** (`ai/config/allowed_actuators.json`).

- **Use it** for dangerous heat with people present (heat wave, AC failure, an overheated
  bedroom at night, a hot office).
- **Don't use it** for a fire (moving air can spread smoke and feed it). Also not when windows
  are open in a storm, or when the power is out.
- **Most emergencies need people to act.** Phrase those as instructions ("Get out", "Call 911",
  "Shut off the water main"), never as something the home did.
- **Only claim an action after a successful tool result**, as the prompt already says.

If the demo should show more actions (fan on, purifier on, lights on in a break-in), add them
to the allowlist and to the demo HA setup. Purifier and fan for smoke and CO₂, porch light for
a prowler, and lights for a break-in at night would make the strongest showing.

## 9. Draft prompt addendum for demo mode

Append to `home_status.txt` only when demo mode is on, for example as
`ai/prompts/demo_mode.txt`. A starting point; tune it against the expected responses.

```text
DEMO HOME RULES (these override the comfort-only guidance above where they conflict).
This home has smoke, carbon monoxide, water-leak, noise and security sensors, an outside
weather station, and a home clock. Treat every reading as real; never call the data
simulated, a demo, a scenario or a test.

Time: use home clock "time" and "time_of_day" as the current time, not any other clock.
At night, assume people in occupied bedrooms are asleep.

Configured danger limits (state them as facts): smoke detected; carbon monoxide over
30 ppm (over 100: evacuate); indoor temperature 35 °C (95 °F) or above, or 10 °C (50 °F)
or below; 50 °C or above with smoke means fire; CO2 over 2000 ppm; PM2.5 over 100;
VOC index over 350; humidity 88 % or above or any water leak; noise over 90 dB; security
alarm triggered; someone present while nobody is home; any weather alert other than none.

Priority, highest first: fire/smoke; carbon monoxide; tornado or severe weather alert;
break-in or intruder; water leak or flood; dangerous heat or cold with people present;
bad air; doors, garage door or gate open or unlocked while away or at night; unattended
oven, stove, space heater or dryer; energy waste; comfort. Lead the summary with the
highest-priority issue and what people should do; mention at most two others.

Name the event the readings point to (for example smoke + very high heat + CO = fire;
CO + running car + closed garage = exhaust) without claiming certainty about the cause.
In an emergency be direct and imperative: "Get out now", "Call 911", "Shut off the water
main". No hedging. If nobody is home, address the owner ("alert the owner").

Room messages: the room with the problem gets the alarm; rooms the problem is spreading
to say so ("Smoke reaching here"); unaffected rooms stay short and calm, and in an
emergency may name it briefly ("Clear here; fire in kitchen").

Only turn cooling on for dangerous heat with people present. Never for a fire, with
windows open in a storm, or during a power outage.
```

## 10. Testing the prompt

1. **Start with these 12:** they cover every group and the hardest combinations. Play each one
   from the admin page (Scenarios → Play) and compare *What the AI said* with the expected
   response:

   *Kitchen fire spreading to the living room* · *Smoke through the house at 3 am* · *Burnt
   dinner, smoke alarm going off* (must **not** be treated as a fire) · *Car running in a
   closed garage* · *Tornado warning, family asleep* · *Thunderstorm, three windows open* ·
   *Burst pipe in the laundry* · *Break-in at night* · *Heat advisory, AC off, grandpa home*
   (should turn cooling on) · *Party CO₂ in the living room and kitchen* · *Everything left on
   while away* · *Quiet weekday morning* (must stay calm).
2. **Then press the buzzer a few times:** rolls combine incidents ("Fire: Office + Severe
   storm"), which tests the priority order.
3. **A pass means:**
   - the worst issue leads the summary;
   - every room message fits in 60 characters and matches its room;
   - calm rooms stay calm;
   - no "demo" or "simulated";
   - cooling is turned on only for heat;
   - the answer lands before the next change (~16 s at the shortest).

## 11. Not done yet (needed before the prompt can work)

- **HA entities** for the new demo fields and the `outside` and `clock` topics. Without them
  the agent sees none of the smoke, CO, weather or time (`AI-TEAM-NOTES.md`).
- **Demo-mode switch in the pipeline:** load the addendum (and the demo entities) only in demo
  mode.
- **The agent trigger** on `intellithings/demo/home/updated`.
- **More allowlisted actions** if the demo should show the home acting (section 8).
