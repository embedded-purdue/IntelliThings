# Demo device inventory

## Room-topic payloads

Real-node `intellithings/<node_id>/sensors` payloads still include `node_id`. This replaces the earlier whole-house 

below are all of the proposed demo topics with their expected payloads

`Device / household states` are to be considered in the emulator program so that the AI is acutally making changes to the home enviornment

## `intellithings/demo/master_bedroom`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `ac_mode` | string | `"off"` | `"off"` / `"cool"` |
| `ac_target_temperature_c` | number | `22.0` | °C; target limits to be agreed |
| `blinds_position_pct` | integer | `0` | 0–100; 0 closed, 100 open |
| `humidifier_on` | boolean | `false` | `true` / `false` |
| `humidifier_target_humidity_pct` | number | `45.0` | %RH; target limits to be agreed |
| `window_open` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/second_bedroom`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `ac_mode` | string | `"off"` | `"off"` / `"cool"` |
| `ac_target_temperature_c` | number | `22.0` | °C; target limits to be agreed |
| `window_open` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/kitchen`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `blinds_position_pct` | integer | `0` | 0–100; 0 closed, 100 open |
| `purifier_on` | boolean | `false` | `true` / `false` |
| `window_open` | boolean | `false` | `true` / `false` |
| `oven_on` | boolean | `false` | `true` / `false` |
| `microwave_on` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/living_room`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `ac_mode` | string | `"off"` | `"off"` / `"cool"` |
| `ac_target_temperature_c` | number | `22.0` | °C; target limits to be agreed |
| `tv_on` | boolean | `false` | `true` / `false` |
| `blinds_position_pct` | integer | `0` | 0–100; 0 closed, 100 open |
| `vacuum_state` | string | `"docked"` | `"docked"` / `"cleaning"` / `"returning"` |
| `window_open` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/bathroom`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `exhaust_fan_on` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/garage`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `door_open` | boolean | `false` | `true` / `false` |
| `car` | string | `"parked"` | `"away"` / `"parked"` / `"running"` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/office`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/laundry`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `washer_on` | boolean | `false` | `true` / `false` |
| `dryer_on` | boolean | `false` | `true` / `false` |
| **Sensor readings** | | | |
| `temperature_c` | number | `22.4` | °C |
| `humidity_pct` | number | `41.2` | %RH |
| `voc_index` | integer | `112` | VOC index |
| `co2_ppm` | integer | `684` | ppm |
| `lux` | number | `312.5` | lux |
| `distance_mm` | integer | `1180` | mm |
| `pm1_0_ugm3` | integer | `3` | µg/m³ |
| `pm2_5_ugm3` | integer | `5` | µg/m³ |
| `pm10_ugm3` | integer | `7` | µg/m³ |
| `presence` | boolean | `true` | Room occupied |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/home`

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| **Device / household states** | | | |
| `light_on` | boolean | `false` | `true` / `false` |
| `fan_on` | boolean | `false` | `true` / `false` |
| `front_door_locked` | boolean | `false` | `true` / `false` |
| `anyone_home` | boolean | `false` | `true` / `false` |
| `front_door_light_on` | boolean | `false` | `true` / `false` |
| `doorbell_motion` | boolean | `false` | `true` / `false` |
| **Metadata** | | | |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |

## `intellithings/demo/home/doorbell`

Separate event topic: QoS 1, **not retained**. Publish once per press; consumers should deduplicate repeated `event_id` values.

| JSON key | Type | Example value | Meaning / allowed values |
|---|---|---|---|
| `event` | string | `"doorbell_pressed"` | Doorbell press event; not a room snapshot state |
| `event_id` | string | `"boot-7-press-12"` | Unique per press, including across reboots |
| `ts` | string | `"2026-11-08T12:00:00-05:00"` | ISO 8601 with timezone; omit until clock syncs |


## Integration still to settle

- MQTT contract sync, command topics, target limits, publish/inference timing, and scenario roll/hold durations.
- HA entity mappings and switching the agent between demo and real context; room names must map to the existing bedroom/kitchen/living-room display outputs.
- Simulator feedback: apply AI commands, reflect their effects, and prevent later snapshots from silently overwriting them; extend the agent beyond its current single turn-on action.
- Buzzer GPIO and hybrid-display node selection; verify press → snapshot → HA → AI action → simulation/dashboard/display end to end.

Existing contracts: [MQTT](../../docs/interfaces/mqtt.md), [HA entities](../../docs/interfaces/ha-entities.md). Existing implementation and scenario values: [emulator dataset](../emulator/esp32_c3_emulator/demo/demo_home.json). Dashboard implementation: [floor-plan plan](3d-floorplan-plan.md).


## Demo master v1.4.0 additions (AI integration, December 11)

Implemented from the supplied AI-team handoff. New fields are read-only observations;
intent helpers remain separate and do not modify the demo master. Register the 55
new HA entities with `ai/tools/register_demo_observations.py --publish`.
The checked-in machine-readable additions are `ai/config/demo_v1_4_fields.json`.
MQTT uses metric units regardless of the demo page's visitor display units.
A single pressure snapshot cannot establish a falling trend. The listed normal
ranges are demo scenario bands, not universal safety guarantees.

### `intellithings/demo/outside` (new topic)

| Field | Type | Unit | Range | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|---|
| `weather_condition` | option | | `clear`, `cloudy`, `rain`, `thunderstorm`, `snow`, `hail`, `fog`, `windy` | clear, cloudy, rain, fog | The weather right now | sensor, `enum` |
| `weather_alert` | option | | `none`, `heat_advisory`, `winter_storm`, `severe_thunderstorm`, `tornado_warning`, `flood_warning`, `high_wind`, `air_quality_alert` | none | An official weather alert | sensor, `enum` |
| `temperature_c` | number (1 dec.) | °C | −35 to 50 | 5 to 30 | Outdoor temperature | sensor, `temperature` |
| `humidity_pct` | number | % | 5 to 100 | 30 to 85 | Outdoor humidity | sensor, `humidity` |
| `wind_speed_kmh` | number | km/h | 0 to 200 | 0 to 30 | Wind speed | sensor, `wind_speed` |
| `wind_gust_kmh` | number | km/h | 0 to 300 | 0 to 50 | Gusts | sensor, `wind_speed` |
| `rain_rate_mmh` | number (1 dec.) | mm/h | 0 to 150 | 0 to 10 | Rain (or snow/hail) rate | sensor, `precipitation_intensity` |
| `pressure_hpa` | number | hPa | 940 to 1050 | 1003 to 1028 | Air pressure; low and falling means a storm | sensor, `atmospheric_pressure` |
| `uv_index` | number | | 0 to 13 | 0 to 7 | UV index (0 at night) | sensor |
| `aqi` | number | AQI | 0 to 500 | 0 to 60 | Outdoor air quality index (wildfire smoke) | sensor, `aqi` |
| `pm2_5_ugm3` | number | µg/m³ | 0 to 500 | 2 to 15 | Outdoor PM2.5 | sensor, `pm25` |
| `yard_motion` | bool | | | false | Motion in the yard | binary_sensor, `motion` |
| `gate_open` | bool | | | false | Yard gate open | binary_sensor, `opening` |
| `sprinkler_on` | bool | | | either | Lawn sprinkler running | binary_sensor, `running` |
| `patio_light_on` | bool | | | either | Patio light | binary_sensor, `light` |

### `intellithings/demo/home` (6 new fields)

| Field | Type | Unit | Range | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|---|
| `back_door_locked` | bool | | | either | `true` = locked | binary_sensor, `lock` (on = unlocked: invert) |
| `security_alarm` | option | | `disarmed`, `armed_home`, `armed_away`, `triggered` | all but triggered | The security system | sensor, `enum` |
| `water_main_open` | bool | | | either (usually true) | The main water valve | binary_sensor, `opening` |
| `power_outage` | bool | | | false | `true` = the power is out | binary_sensor, `problem` |
| `occupants` | number | people | 0 to 40 | 0 to 6 | People home | sensor |
| `power_usage_w` | number | W | 0 to 20000 | 100 to 3000 | Whole-house power use | sensor, `power` |

### Every room (`master_bedroom`, `second_bedroom`, `kitchen`, `living_room`, `bathroom`, `garage`, `office`, `laundry`)

| Field | Type | Unit | Range | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|---|
| `co_ppm` | number | ppm | 0 to 500 | 0 to 9 | Carbon monoxide. Over 30 is dangerous | sensor, `carbon_monoxide` |
| `noise_db` | number | dB | 20 to 130 | 25 to 60 | Sound level (breaking glass, alarms, parties) | sensor, `sound_pressure` |
| `smoke_detected` | bool | | | false | Smoke alarm | binary_sensor, `smoke` |

### Some rooms

| Field | Rooms | Type | Normal | Meaning | Suggested HA |
|---|---|---|---|---|---|
| `water_leak` | kitchen, bathroom, garage, laundry | bool | false | Water on the floor | binary_sensor, `moisture` |
| `window_open` | office, bathroom (the bedrooms, kitchen and living room already had one) | bool | either | Window open | binary_sensor, `window` |
| `stove_on` | kitchen | bool | either | Gas stove burner on | binary_sensor, `running` |
| `fridge_door_open` | kitchen | bool | false | Fridge door left open | binary_sensor, `door` |
| `fireplace_on` | living room | bool | either | Fireplace burning (CO risk) | binary_sensor, `running` |
| `space_heater_on` | master bedroom | bool | either | Portable space heater (fire risk) | binary_sensor, `running` |

### Wider limits on existing fields

The normal ranges didn't change; only the caps (the furthest a value can go) did, so fires,
freezes and floods can show real numbers:

| Field (every room) | Old caps | New caps |
|---|---|---|
| `temperature_c` | 15.6 to 37.8 °C (garage −10 to 45) | **−20 to 95 °C** (garage −35 to 95) |
| `humidity_pct` | 15 to 85 % (garage 15 to 90) | 5 to 100 % |
| `co2_ppm` | 400 to 3000 | 400 to 5000 |
| `pm2_5_ugm3` | 0 to 300 | 0 to 500 (PM1.0 up to 350, PM10 up to 700) |

Also, `home.doorbell_motion` and `garage.door_open` now count as abnormal when `true` (amber on
the demo page). The payloads didn't change.
