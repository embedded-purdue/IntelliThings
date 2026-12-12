#include "demo_home.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

enum { TOD_MORNING, TOD_AFTERNOON, TOD_EVENING, TOD_NIGHT };
enum { CAR_AWAY, CAR_PARKED, CAR_RUNNING };

#define MAX_AREAS 16
#define LIMIT_ABS 100000.0f  // no limit can go beyond +-this

static int s_tod = -1, s_anyone = -1, s_weather = -1, s_outage = -1, s_time = -1;
static uint16_t s_watts[DEMO_MAX_ENTITIES];  // power use when the device is on (FILL_POWER)
static struct {
    int presence, light, pm25;
} s_area[MAX_AREAS];
static int s_nodes[DEMO_MAX_NODES];
static int s_node_count;
static demo_limit_t s_lim[DEMO_MAX_ENTITIES];

static int find_in_area(int area, const char *field)
{
    for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
        if (DEMO_ENTITIES[e].area == area && strcmp(DEMO_ENTITIES[e].field, field) == 0) {
            return e;
        }
    }
    return -1;
}

// Rough power draw of a device that is on, by field name (FILL_POWER).
static const struct {
    const char *field;
    uint16_t w;
} WATTS[] = {
    {"light_on", 60},     {"front_door_light_on", 40}, {"patio_light_on", 40}, {"fan_on", 50},
    {"exhaust_fan_on", 30}, {"ac_mode", 1500},          {"tv_on", 150},         {"oven_on", 2400},
    {"stove_on", 1800},   {"microwave_on", 1100},      {"dryer_on", 3000},     {"washer_on", 500},
    {"space_heater_on", 1500}, {"humidifier_on", 40},  {"purifier_on", 50},    {"vacuum_state", 60},
    {"sprinkler_on", 20}, {"fridge_door_open", 150},
};

void demo_home_init(void)
{
    s_tod = demo_entity_find("home.time_of_day");
    s_anyone = demo_entity_find("home.anyone_home");
    s_weather = demo_entity_find("outside.weather_condition");
    s_outage = demo_entity_find("home.power_outage");
    s_time = demo_entity_find("home.time");
    for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
        s_watts[e] = 0;
        for (size_t i = 0; i < sizeof(WATTS) / sizeof(WATTS[0]); i++) {
            if (DEMO_ENTITIES[e].kind == KIND_DEVICE && strcmp(DEMO_ENTITIES[e].field, WATTS[i].field) == 0) {
                s_watts[e] = WATTS[i].w;
            }
        }
    }
    s_node_count = 0;
    for (int a = 0; a < DEMO_AREA_COUNT && a < MAX_AREAS; a++) {
        s_area[a].presence = find_in_area(a, "presence");
        s_area[a].light = find_in_area(a, "light_on");
        s_area[a].pm25 = find_in_area(a, "pm2_5_ugm3");
        if (DEMO_AREAS[a].node_room[0] && s_node_count < DEMO_MAX_NODES) {
            s_nodes[s_node_count++] = a;
        }
    }
    demo_limits_reset();
}

int demo_entity_find(const char *key)
{
    for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
        if (strcmp(DEMO_ENTITIES[e].key, key) == 0) {
            return e;
        }
    }
    return -1;
}

static uint32_t fnv(uint32_t h, const char *s)
{
    for (; *s; s++) {
        h = (h ^ (uint8_t)*s) * 16777619u;
    }
    return (h ^ 0xFF) * 16777619u;
}

uint32_t demo_schema_hash(void)
{
    uint32_t h = 2166136261u;
    for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
        const demo_entity_t *d = &DEMO_ENTITIES[e];
        h = fnv(h, d->key);
        h = (h ^ d->type) * 16777619u;
        for (int i = 0; i < d->n_options; i++) {
            h = fnv(h, d->options[i]);
        }
    }
    return h;
}

int demo_node_count(void)
{
    return s_node_count;
}

int demo_node_area(int n)
{
    return (n >= 0 && n < s_node_count) ? s_nodes[n] : -1;
}

// ---------------------------------------------------------------------------
// Limits

const demo_limit_t *demo_limit(int e)
{
    return &s_lim[e];
}

void demo_limits_reset(void)
{
    for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
        const demo_entity_t *d = &DEMO_ENTITIES[e];
        s_lim[e] = (demo_limit_t){d->min, d->max, d->nmin, d->nmax};
    }
}

bool demo_limit_is_default(int e)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    const demo_limit_t *l = &s_lim[e];
    return l->min == d->min && l->max == d->max && l->nmin == d->nmin && l->nmax == d->nmax;
}

static float round_dec(float v, int dec)
{
    float p = powf(10.0f, (float)dec);
    return roundf(v * p) / p;
}

bool demo_limit_set(int e, const demo_limit_t *in, char *msg, size_t len)
{
    if (e < 0 || e >= DEMO_ENTITY_COUNT) {
        snprintf(msg, len, "unknown entity");
        return false;
    }
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    demo_limit_t l = *in;
    if (!isfinite(l.min) || !isfinite(l.max) || !isfinite(l.nmin) || !isfinite(l.nmax)) {
        snprintf(msg, len, "%s: limits must be numbers", d->key);
        return false;
    }
    switch (d->type) {
    case DEMO_ENUM:
        snprintf(msg, len, "%s: options have no limits to edit", d->key);
        return false;
    case DEMO_BOOL:
        if (l.nmin < 0 || l.nmin > 1) {
            snprintf(msg, len, "%s: the chance of %s must be 0..1", d->key, d->options[1]);
            return false;
        }
        l.min = 0;
        l.max = 1;
        l.nmax = 0;
        break;
    default:
        l.min = round_dec(l.min, d->dec);
        l.max = round_dec(l.max, d->dec);
        l.nmin = round_dec(l.nmin, d->dec);
        l.nmax = round_dec(l.nmax, d->dec);
        if (fabsf(l.min) > LIMIT_ABS || fabsf(l.max) > LIMIT_ABS || !(l.min < l.max)) {
            snprintf(msg, len, "%s: caps must be low < high", d->key);
            return false;
        }
        if (d->derive == DERIVE_NONE && !(l.min <= l.nmin && l.nmin <= l.nmax && l.nmax <= l.max)) {
            snprintf(msg, len, "%s: the normal range must sit inside the caps", d->key);
            return false;
        }
        if (d->derive != DERIVE_NONE) {
            l.nmin = l.min;  // derived values have no normal range of their own
            l.nmax = l.max;
        }
        break;
    }
    s_lim[e] = l;
    return true;
}

// ---------------------------------------------------------------------------
// Random numbers (xorshift32: small, and the same sequence on any host)

static uint32_t next(uint32_t *r)
{
    uint32_t x = *r ? *r : 0x2545F491u;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *r = x;
    return x;
}

static float rnd01(uint32_t *r)
{
    return (float)(next(r) >> 8) * (1.0f / 16777216.0f);
}

static float uniform(uint32_t *r, float a, float b)
{
    return a + (b - a) * rnd01(r);
}

static float tidy(int e, float v)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    if (d->type == DEMO_NUM) {
        v = round_dec(v, d->dec);
    }
    return v < s_lim[e].min ? s_lim[e].min : v > s_lim[e].max ? s_lim[e].max : v;
}

static float pick_option(uint32_t *r, int n, uint16_t mask)
{
    if (!mask) {
        mask = (uint16_t)((1u << n) - 1);
    }
    int count = 0;
    for (int i = 0; i < n; i++) {
        count += (mask >> i) & 1;
    }
    int k = (int)(next(r) % (uint32_t)count);
    for (int i = 0; i < n; i++) {
        if (((mask >> i) & 1) && k-- == 0) {
            return (float)i;
        }
    }
    return 0;
}

// ---------------------------------------------------------------------------
// Fill, abnormal and derive rules

// The current weather option's name ("" without a weather entity).
static const char *weather(const float *v)
{
    if (s_weather < 0) {
        return "";
    }
    const demo_entity_t *d = &DEMO_ENTITIES[s_weather];
    int i = (int)v[s_weather];
    return (i >= 0 && i < d->n_options) ? d->options[i] : "";
}

// Time of day of a clock time (minutes after midnight): night 21:00-04:59, morning
// 05:00-11:59, afternoon 12:00-16:59, evening 17:00-20:59 (also tod_of() in tools/gen_demo.py).
static int tod_of(int minutes)
{
    int m = ((minutes % 1440) + 1440) % 1440;
    if (m >= 21 * 60 || m < 5 * 60) {
        return TOD_NIGHT;
    }
    return m < 12 * 60 ? TOD_MORNING : m < 17 * 60 ? TOD_AFTERNOON : TOD_EVENING;
}

// A random time inside time of day tod, in 5-minute steps.
static float time_in(int tod, uint32_t *r)
{
    static const int START[] = {5 * 60, 12 * 60, 17 * 60, 21 * 60};  // TOD_* order
    static const int LEN[] = {7 * 60, 5 * 60, 4 * 60, 8 * 60};
    if (tod < 0 || tod > TOD_NIGHT) {
        tod = TOD_AFTERNOON;
    }
    return (float)((START[tod] + 5 * (int)(next(r) % (uint32_t)(LEN[tod] / 5))) % 1440);
}

static bool is_on(int e, float v)
{
    return DEMO_ENTITIES[e].type == DEMO_ENUM ? v >= 1.0f : v >= 0.5f;
}

static float fill_value(int e, const float *v, uint32_t *r)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    const demo_area_t *a = &DEMO_AREAS[d->area];
    const demo_limit_t *l = &s_lim[e];
    bool anyone = s_anyone < 0 || v[s_anyone] >= 0.5f;
    int tod = s_tod < 0 ? TOD_AFTERNOON : (int)v[s_tod];

    switch (d->fill) {
    case FILL_PRESENCE:
        if (!anyone) {
            return 0;
        }
        if (tod == TOD_NIGHT) {
            return rnd01(r) < (a->sleep_area ? 0.9f : 0.05f);
        }
        return rnd01(r) < l->nmin;
    case FILL_LIGHT: {
        int pe = s_area[d->area].presence;
        if (pe < 0 || v[pe] < 0.5f || (s_outage >= 0 && v[s_outage] >= 0.5f)) {
            return 0;
        }
        switch (tod) {
        case TOD_NIGHT:
            return a->sleep_area ? 0 : 1;  // asleep in the bedrooms
        case TOD_EVENING:
            return 1;
        case TOD_MORNING:
            return rnd01(r) < 0.5f;
        default:
            return rnd01(r) < 0.2f;
        }
    }
    case FILL_LOCK:
        return (!anyone || tod == TOD_NIGHT) ? 1 : (rnd01(r) < 0.5f);
    case FILL_CAR:
        return !anyone ? CAR_AWAY : (rnd01(r) < 0.8f ? CAR_PARKED : CAR_AWAY);
    case FILL_OFF:
        return 0;
    case FILL_OCCUPANTS: {
        if (!anyone) {
            return 0;
        }
        int n = 0;
        for (int a = 0; a < DEMO_AREA_COUNT && a < MAX_AREAS; a++) {
            n += s_area[a].presence >= 0 && v[s_area[a].presence] >= 0.5f;
        }
        return tidy(e, (float)((n ? n : 1) + (int)(next(r) % 2)));
    }
    case FILL_ALARM:
        return !anyone ? 2 : tod == TOD_NIGHT ? 1 : 0;  // armed_away, armed_home, disarmed
    case FILL_RAIN: {
        const char *w = weather(v);
        if (!strcmp(w, "rain")) {
            return tidy(e, uniform(r, 1, 8));
        }
        if (!strcmp(w, "thunderstorm")) {
            return tidy(e, uniform(r, 10, 40));
        }
        if (!strcmp(w, "hail")) {
            return tidy(e, uniform(r, 5, 20));
        }
        return !strcmp(w, "snow") ? tidy(e, uniform(r, 1, 5)) : 0;
    }
    case FILL_UV: {
        if (tod == TOD_NIGHT || tod == TOD_EVENING) {
            return 0;
        }
        float uv = tod == TOD_MORNING ? uniform(r, 1, 3) : uniform(r, 3, 8);
        const char *w = weather(v);
        if (!strcmp(w, "cloudy")) {
            uv *= 0.6f;
        } else if (strcmp(w, "clear") && strcmp(w, "windy")) {
            uv *= 0.3f;
        }
        return tidy(e, uv);
    }
    case FILL_TIME:
        return time_in(tod, r);
    case FILL_POWER: {
        if (s_outage >= 0 && v[s_outage] >= 0.5f) {
            return 0;
        }
        float w = uniform(r, 200, 350);
        for (int i = 0; i < DEMO_ENTITY_COUNT; i++) {
            if (s_watts[i] && is_on(i, v[i])) {
                w += s_watts[i];
            }
        }
        return tidy(e, w);
    }
    case FILL_BLINDS:
        switch (tod) {
        case TOD_NIGHT:
            return tidy(e, 0);
        case TOD_EVENING:
            return tidy(e, 10.0f * floorf(uniform(r, 0, 3.99f)));
        default:
            return tidy(e, 10.0f * floorf(uniform(r, 5, 10.99f)));
        }
    default:
        break;
    }
    switch (d->type) {
    case DEMO_NUM:
        return tidy(e, uniform(r, l->nmin, l->nmax));
    case DEMO_BOOL:
        return rnd01(r) < l->nmin;
    default:
        return pick_option(r, d->n_options, d->normal_mask);
    }
}

static float any_value(int e, uint32_t *r)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    switch (d->type) {
    case DEMO_NUM:
        return tidy(e, uniform(r, s_lim[e].min, s_lim[e].max));
    case DEMO_BOOL:
        return rnd01(r) < 0.5f;
    default:
        return pick_option(r, d->n_options, 0);
    }
}

static float derive(int e, const float *v, uint32_t *r)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    int pm25 = s_area[d->area].pm25, light = s_area[d->area].light;
    int pres = s_area[d->area].presence;
    int tod = s_tod < 0 ? TOD_AFTERNOON : (int)v[s_tod];
    switch (d->derive) {
    case DERIVE_PM1:
        return tidy(e, pm25 < 0 ? 0 : v[pm25] * 0.65f);
    case DERIVE_PM10:
        return tidy(e, pm25 < 0 ? 0 : v[pm25] * 1.4f);
    case DERIVE_LUX:
        if (light >= 0 && v[light] >= 0.5f) {
            return tidy(e, uniform(r, 250, 600));
        }
        switch (tod) {
        case TOD_MORNING:
            return tidy(e, uniform(r, 100, 500));
        case TOD_AFTERNOON:
            return tidy(e, uniform(r, 200, 800));
        case TOD_EVENING:
            return tidy(e, uniform(r, 5, 60));
        default:
            return tidy(e, uniform(r, 0, 3));
        }
    case DERIVE_DISTANCE:
        return (pres >= 0 && v[pres] >= 0.5f) ? tidy(e, uniform(r, 300, 900))
                                              : tidy(e, uniform(r, 1000, 1200));
    default:
        return v[e];
    }
}

// ---------------------------------------------------------------------------

void demo_scenario_from_builtin(demo_scenario_t *out, int b)
{
    memset(out, 0, sizeof(*out));
    const demo_builtin_t *p = &DEMO_BUILTIN[b];
    strlcpy(out->name, p->name, sizeof(out->name));
    out->group = p->group;
    out->flags = p->flags;
    strlcpy(out->expect, p->expect, sizeof(out->expect));
    out->n_sets = p->n_sets > DEMO_MAX_SETS ? DEMO_MAX_SETS : p->n_sets;
    memcpy(out->sets, p->sets, out->n_sets * sizeof(demo_set_t));
}

bool demo_value_check(int e, float v, char *msg, size_t len)
{
    if (e < 0 || e >= DEMO_ENTITY_COUNT) {
        snprintf(msg, len, "unknown entity");
        return false;
    }
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    switch (d->type) {
    case DEMO_NUM:
        if (!isfinite(v) || v < s_lim[e].min || v > s_lim[e].max) {
            snprintf(msg, len, "%s must be %g..%g", d->key, (double)s_lim[e].min,
                     (double)s_lim[e].max);
            return false;
        }
        return true;
    case DEMO_BOOL:
        if (v != 0 && v != 1) {
            snprintf(msg, len, "%s must be true or false", d->key);
            return false;
        }
        return true;
    default:
        if (v != floorf(v) || v < 0 || v >= d->n_options) {
            snprintf(msg, len, "%s: unknown option", d->key);
            return false;
        }
        return true;
    }
}

// Fill pass of entity e: 0 time of day and anyone home (every rule reads them), 1 presence and
// the weather (the light, occupants, rain and UV rules read them), 2 the rest, 3 derived values
// and power use (which reads every device). Table order is the payload order, so the rules can't
// rely on it.
static int pass_of(int e)
{
    if (e == s_tod || e == s_anyone || e == s_time) {
        return 0;  // the time comes after the time of day in the table, so it can read it
    }
    if (DEMO_ENTITIES[e].derive != DERIVE_NONE || DEMO_ENTITIES[e].fill == FILL_POWER) {
        return 3;
    }
    return (DEMO_ENTITIES[e].fill == FILL_PRESENCE || e == s_weather) ? 1 : 2;
}

// Every entity that isn't in set[] from the fill rules, then the derived values. A set time
// decides the time of day.
static void fill_rest(demo_values_t *out, bool *set, uint32_t *r)
{
    if (s_time >= 0 && s_tod >= 0 && set[s_time]) {
        out->v[s_tod] = (float)tod_of((int)out->v[s_time]);
        set[s_tod] = true;
    }
    for (int pass = 0; pass < 4; pass++) {
        for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
            if (!set[e] && pass_of(e) == pass) {
                out->v[e] = DEMO_ENTITIES[e].derive != DERIVE_NONE ? derive(e, out->v, r)
                                                                   : fill_value(e, out->v, r);
            }
        }
    }
}

void demo_fill_scenario(demo_values_t *out, const demo_scenario_t *s)
{
    bool set[DEMO_MAX_ENTITIES] = {false};
    uint32_t r = fnv(0x9E3779B9u, s->name);  // same scenario, same values
    memset(out, 0, sizeof(*out));
    for (int i = 0; i < s->n_sets && i < DEMO_MAX_SETS; i++) {
        int e = s->sets[i].entity;
        if (e < DEMO_ENTITY_COUNT) {
            out->v[e] = tidy(e, s->sets[i].value);
            set[e] = true;
        }
    }
    fill_rest(out, set, &r);
}

// ---------------------------------------------------------------------------
// Incident rolls

static int pick_area(uint16_t mask, uint32_t *r)
{
    int count = 0;
    for (int a = 0; a < DEMO_AREA_COUNT; a++) {
        count += (mask >> a) & 1;
    }
    if (!count) {
        return -1;
    }
    int k = (int)(next(r) % (uint32_t)count);
    for (int a = 0; a < DEMO_AREA_COUNT; a++) {
        if (((mask >> a) & 1) && k-- == 0) {
            return a;
        }
    }
    return -1;
}

static float effect_value(int e, const demo_effect_t *f, uint32_t *r)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    switch (d->type) {
    case DEMO_ENUM:
        return pick_option(r, d->n_options, f->opts);
    case DEMO_BOOL:
        return f->lo;
    default:
        return tidy(e, f->lo == f->hi ? f->lo : uniform(r, f->lo, f->hi));
    }
}

// False if one of the incident's whole-house values contradicts one already set (someone home
// vs. nobody home, night vs. afternoon).
static bool compatible(const demo_incident_t *inc, const bool *set, const float *v)
{
    for (int i = 0; i < inc->n_effects; i++) {
        const demo_effect_t *f = &inc->effects[i];
        if (f->scope != EFF_SET || f->entity < 0 || !set[f->entity]) {
            continue;
        }
        const demo_entity_t *d = &DEMO_ENTITIES[f->entity];
        float x = v[f->entity];
        if ((d->type == DEMO_BOOL && x != f->lo) ||
            (d->type == DEMO_ENUM && !((f->opts >> (int)x) & 1))) {
            return false;
        }
    }
    return true;
}

// A value outside entity e's normal range, for random rolls: numbers between the normal edge
// and the cap (the high side 70 % of the time when there's room on both sides, closer to the
// edge more often, never right at it), bools the abnormal side (50/50 for devices with no
// normal), options one that isn't normal.
static float wild_value(int e, uint32_t *r)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    const demo_limit_t *l = &s_lim[e];
    switch (d->type) {
    case DEMO_NUM: {
        float below = l->nmin - l->min, above = l->max - l->nmax;
        if (below <= 0 && above <= 0) {
            return tidy(e, uniform(r, l->nmin, l->nmax));
        }
        bool high = above > 0 && (below <= 0 || rnd01(r) < 0.7f);
        float u = rnd01(r);
        u = 0.1f + 0.9f * u * sqrtf(u);
        return tidy(e, high ? l->nmax + above * u : l->nmin - below * u);
    }
    case DEMO_BOOL:
        if (d->normal_mask == 1 || d->normal_mask == 2) {
            return d->normal_mask == 1 ? 1 : 0;
        }
        return rnd01(r) < 0.5f;
    default: {
        uint16_t all = (uint16_t)((1u << d->n_options) - 1);
        uint16_t bad = d->normal_mask ? (uint16_t)(all & ~d->normal_mask) : 0;
        return pick_option(r, d->n_options, bad ? bad : all);
    }
    }
}

// Whether a random roll may push entity e out of normal: not the time, who's home, who's
// where, or values worked out from others (people count, power use, derived readings).
static bool wild_ok(int e)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    return d->kind != KIND_CONTEXT && e != s_anyone && d->derive == DERIVE_NONE &&
           d->fill != FILL_PRESENCE && d->fill != FILL_POWER && d->fill != FILL_OCCUPANTS &&
           d->fill != FILL_TIME;
}

// Appends a and b to buf only if both fit whole; false (buf unchanged) if they don't.
static bool append2(char *buf, size_t len, const char *a, const char *b)
{
    size_t n = strlen(buf), la = strlen(a), lb = strlen(b);
    if (n + la + lb + 1 > len) {
        return false;
    }
    memcpy(buf + n, a, la);
    memcpy(buf + n + la, b, lb + 1);
    return true;
}

// Applies incident inc to the rooms it hits and the whole house; returns the areas it used.
static uint16_t apply_incident(const demo_incident_t *inc, uint16_t used, demo_values_t *out, bool *set,
                               uint32_t *r, char *name, size_t nlen)
{
    int rooms[6], n = 0;
    if (inc->max_rooms && inc->origin) {
        uint16_t m = inc->origin & ~used;
        rooms[n++] = pick_area(m ? m : inc->origin, r);
        int want = inc->min_rooms + (int)(next(r) % (uint32_t)(inc->max_rooms - inc->min_rooms + 1));
        uint16_t chosen = 1u << rooms[0];
        while (n < want && n < 6) {
            int a = pick_area(inc->spread & ~used & ~chosen, r);
            if (a < 0) {
                break;
            }
            rooms[n++] = a;
            chosen |= 1u << a;
        }
    }
    bool has_next = false;
    for (int i = 0; i < inc->n_effects; i++) {
        has_next |= inc->effects[i].scope == EFF_NEXT;
    }
    for (int i = 0; i < inc->n_effects; i++) {
        const demo_effect_t *f = &inc->effects[i];
        // A whole-house value an earlier incident set stays (compatible() checked it fits).
        if (f->scope == EFF_SET && f->entity >= 0 && f->entity < DEMO_ENTITY_COUNT && !set[f->entity]) {
            out->v[f->entity] = effect_value(f->entity, f, r);
            set[f->entity] = true;
        }
    }
    uint16_t hit = 0;
    for (int k = 0; k < n; k++) {
        int scope = (k == 0 || !has_next) ? EFF_FIRST : EFF_NEXT;
        for (int i = 0; i < inc->n_effects; i++) {
            const demo_effect_t *f = &inc->effects[i];
            int e = f->scope == scope ? find_in_area(rooms[k], f->field) : -1;
            if (e >= 0) {
                out->v[e] = effect_value(e, f, r);
                set[e] = true;
            }
        }
        hit |= 1u << rooms[k];
    }
    // "Fire: Kitchen, Living room + Severe storm": the rooms only for the first incident, and
    // only whole parts that fit.
    if (name && !name[0]) {
        append2(name, nlen, "", inc->label);
        for (int k = 0; k < n && append2(name, nlen, k ? ", " : ": ", DEMO_AREAS[rooms[k]].label); k++) {
        }
    } else if (name) {
        append2(name, nlen, " + ", inc->label);
    }
    return hit;
}

void demo_roll(demo_values_t *out, uint32_t seed, demo_spread_t spread, uint8_t extra_pct,
               demo_roll_info_t *info)
{
    uint32_t r = seed ? seed : 1;
    bool set[DEMO_MAX_ENTITIES] = {false};
    memset(out, 0, sizeof(*out));
    if (info) {
        memset(info, 0, sizeof(*info));
        info->group = -1;
    }
    if (spread == SPREAD_UNIFORM || DEMO_INCIDENT_COUNT == 0) {
        for (int pass = 0; pass < 4; pass++) {
            for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
                if (pass_of(e) == pass) {
                    out->v[e] = DEMO_ENTITIES[e].derive != DERIVE_NONE ? derive(e, out->v, &r)
                                                                       : any_value(e, &r);
                }
            }
        }
        if (s_time >= 0 && s_tod >= 0) {
            out->v[s_tod] = (float)tod_of((int)out->v[s_time]);
        }
        if (info) {
            strlcpy(info->name, "Chaos roll", sizeof(info->name));
        }
        return;
    }
    if (spread == SPREAD_WILD) {
        fill_rest(out, set, &r);  // a normal, consistent home first
        bool wild[DEMO_MAX_ENTITIES] = {false};
        for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
            if (wild_ok(e) && rnd01(&r) * 100.0f < (float)extra_pct) {
                out->v[e] = wild_value(e, &r);
                wild[e] = true;
            }
        }
        // Heavy rain under a clear sky reads as a mistake: the sky follows a wild rain rate.
        int rain = demo_entity_find("outside.rain_rate_mmh");
        if (s_weather >= 0 && rain >= 0 && wild[rain] && out->v[rain] > 0) {
            const char *w = weather(out->v);
            if (!strcmp(w, "clear") || !strcmp(w, "cloudy") || !strcmp(w, "fog") || !strcmp(w, "windy")) {
                const demo_entity_t *d = &DEMO_ENTITIES[s_weather];
                const char *want = out->v[rain] > 30 ? "thunderstorm" : "rain";
                for (int i = 0; i < d->n_options; i++) {
                    if (!strcmp(d->options[i], want)) {
                        out->v[s_weather] = (float)i;
                    }
                }
            }
        }
        bool outage = s_outage >= 0 && out->v[s_outage] >= 0.5f;
        for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
            const demo_entity_t *d = &DEMO_ENTITIES[e];
            if (outage && s_watts[e]) {
                out->v[e] = 0;  // no power, nothing runs
            } else if (!wild[e] && (d->fill == FILL_RAIN || d->fill == FILL_UV || d->fill == FILL_LIGHT)) {
                out->v[e] = fill_value(e, out->v, &r);  // follow the (maybe new) weather and power
            }
        }
        for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
            if (DEMO_ENTITIES[e].derive != DERIVE_NONE || DEMO_ENTITIES[e].fill == FILL_POWER) {
                out->v[e] = DEMO_ENTITIES[e].derive != DERIVE_NONE ? derive(e, out->v, &r)
                                                                   : fill_value(e, out->v, &r);
            }
        }
        if (info) {
            strlcpy(info->name, "Random roll", sizeof(info->name));
        }
        return;
    }
    int want = 1;
    if (rnd01(&r) * 100.0f < (float)extra_pct) {
        want++;
        if (rnd01(&r) * 200.0f < (float)extra_pct) {
            want++;
        }
    }
    uint32_t chosen = 0;
    uint16_t used = 0;
    for (int got = 0, tries = 0; got < want && tries < 24; tries++) {
        int i = (int)(next(&r) % (uint32_t)DEMO_INCIDENT_COUNT);
        const demo_incident_t *inc = &DEMO_INCIDENTS[i];
        if (((chosen >> i) & 1) || !compatible(inc, set, out->v)) {
            continue;
        }
        chosen |= 1u << i;
        used |= apply_incident(inc, used, out, set, &r, info ? info->name : NULL,
                               info ? sizeof(info->name) : 0);
        if (info && got == 0) {
            strlcpy(info->expect, inc->expect, sizeof(info->expect));
            info->group = inc->group;
        }
        got++;
    }
    // No power, nothing runs: an outage turns off every powered device, even one an incident
    // turned on.
    if (s_outage >= 0 && set[s_outage] && out->v[s_outage] >= 0.5f) {
        for (int e = 0; e < DEMO_ENTITY_COUNT; e++) {
            if (s_watts[e]) {
                out->v[e] = 0;
                set[e] = true;
            }
        }
    }
    fill_rest(out, set, &r);
}

bool demo_is_normal(int e, float v)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    switch (d->type) {
    case DEMO_NUM:
        return d->derive != DERIVE_NONE || (v >= s_lim[e].nmin && v <= s_lim[e].nmax);
    case DEMO_ENUM:
        return !d->normal_mask || ((d->normal_mask >> (int)v) & 1);
    default:
        return !d->normal_mask || ((d->normal_mask >> (v >= 0.5f ? 1 : 0)) & 1);
    }
}

int demo_json_value(int e, float v, char *buf, size_t len)
{
    const demo_entity_t *d = &DEMO_ENTITIES[e];
    switch (d->type) {
    case DEMO_NUM:
        if (d->dec == 0) {
            return snprintf(buf, len, "%ld", (long)lroundf(v));
        }
        return snprintf(buf, len, "%.*f", d->dec, (double)v);
    case DEMO_BOOL:
        return snprintf(buf, len, "%s", v >= 0.5f ? "true" : "false");
    default: {
        int i = (int)v;
        return snprintf(buf, len, "\"%s\"", (i >= 0 && i < d->n_options) ? d->options[i] : "");
    }
    }
}

int demo_area_json(const demo_values_t *h, int area, const char *ts, char *buf, size_t len)
{
    int n = snprintf(buf, len, "{");
    bool first = true;
    for (int e = 0; e < DEMO_ENTITY_COUNT && n > 0 && (size_t)n < len; e++) {
        const demo_entity_t *d = &DEMO_ENTITIES[e];
        if (d->area != area || d->internal) {
            continue;
        }
        n += snprintf(buf + n, len - n, "%s\"%s\":", first ? "" : ",", d->field);
        if (n > 0 && (size_t)n < len) {
            n += demo_json_value(e, h->v[e], buf + n, len - n);
        }
        first = false;
    }
    if (ts && n > 0 && (size_t)n < len) {
        n += snprintf(buf + n, len - n, "%s\"ts\":\"%s\"", first ? "" : ",", ts);
    }
    if (n > 0 && (size_t)n < len) {
        n += snprintf(buf + n, len - n, "}");
    }
    return (n > 0 && (size_t)n < len) ? n : -1;
}
