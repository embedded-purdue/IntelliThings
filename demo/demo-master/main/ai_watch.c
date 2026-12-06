#include "ai_watch.h"

#include <stdio.h>
#include <string.h>

#include "cJSON.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

#define TOPIC_SUMMARY "intellithings/ai/summary"
#define TOPIC_STATUS "intellithings/ai/inference_status"
#define TOPIC_ROOMS "intellithings/ai/rooms/+/summary"  // one per HA area (since PR #25)
#define TOPIC_DISPLAY "intellithings/+/display"         // copies for the configured nodes
#define ROOMS_PREFIX "intellithings/ai/rooms/"
#define ROOMS_SUFFIX "/summary"
#define DISPLAY_SUFFIX "/display"
#define MAX_ROOMS 20  // HA areas: the demo's 9 plus the sensor-node rooms, with room to spare
#define MAX_NODES 6
#define TEXT_MAX 256  // summary: at most 255 characters (mqtt.md)
#define ROOM_TEXT_MAX 160  // room text: at most 60 characters, UTF-8 (mqtt.md)
#define KEY_MAX 33
#define TS_MAX 40  // the pipeline sends microseconds: 2026-11-15T20:11:11.653077+00:00

typedef struct {
    bool set;
    char text[TEXT_MAX];
    char ts[TS_MAX];
    int64_t at_us;
} msg_t;

// One room summary (key = room key) or one node's display copy (key = node ID).
typedef struct {
    char key[KEY_MAX];
    char text[ROOM_TEXT_MAX];
    char ts[TS_MAX];
    int64_t at_us;
} entry_t;

typedef struct {
    entry_t e[MAX_ROOMS];
    int n, max;
} list_t;

static SemaphoreHandle_t s_lock, s_copy_lock;
static msg_t s_summary, s_status;
static list_t s_rooms = {.max = MAX_ROOMS}, s_nodes = {.max = MAX_NODES};

void ai_watch_init(void)
{
    s_lock = xSemaphoreCreateMutex();
    s_copy_lock = xSemaphoreCreateMutex();
    configASSERT(s_lock && s_copy_lock);
}

void ai_watch_subscribe(esp_mqtt_client_handle_t client)
{
    esp_mqtt_client_subscribe(client, TOPIC_SUMMARY, 0);
    esp_mqtt_client_subscribe(client, TOPIC_STATUS, 0);
    esp_mqtt_client_subscribe(client, TOPIC_ROOMS, 0);
    esp_mqtt_client_subscribe(client, TOPIC_DISPLAY, 0);
}

// Copies the JSON payload's `key` (and "ts") into text/ts. An empty payload clears it.
static void take(const char *data, int len, const char *key, char *text, size_t text_len, char *ts,
                 bool *set)
{
    text[0] = ts[0] = '\0';
    *set = false;
    cJSON *root = len > 0 ? cJSON_ParseWithLength(data, len) : NULL;
    const cJSON *v = cJSON_GetObjectItemCaseSensitive(root, key);
    const cJSON *t = cJSON_GetObjectItemCaseSensitive(root, "ts");
    if (cJSON_IsString(v)) {
        strlcpy(text, v->valuestring, text_len);
        *set = true;
    }
    if (cJSON_IsString(t)) {
        strlcpy(ts, t->valuestring, TS_MAX);
    }
    cJSON_Delete(root);
}

// Adds, replaces or (empty payload) removes the entry for key[0..kl).
static void upsert(list_t *l, const char *key, int kl, const char *data, int len, int64_t now)
{
    if (kl <= 0 || kl >= KEY_MAX) {
        return;
    }
    int i = 0;
    while (i < l->n && (strncmp(l->e[i].key, key, kl) || l->e[i].key[kl])) {
        i++;
    }
    bool set;
    entry_t r = {.at_us = now};
    memcpy(r.key, key, kl);
    take(data, len, "text", r.text, ROOM_TEXT_MAX, r.ts, &set);
    if (!set && i < l->n) {
        memmove(&l->e[i], &l->e[i + 1], (l->n - i - 1) * sizeof(entry_t));
        l->n--;  // cleared
    } else if (set && i < l->n) {
        l->e[i] = r;
    } else if (set && l->n < l->max) {
        l->e[l->n++] = r;
    }
}

static bool ends_with(const char *s, int len, const char *suffix)
{
    int sl = (int)strlen(suffix);
    return len >= sl && memcmp(s + len - sl, suffix, sl) == 0;
}

void ai_watch_on_data(const esp_mqtt_event_t *ev)
{
    // Whole messages only (they're small); skip the pieces of anything bigger than the buffer.
    if (!ev->topic || ev->current_data_offset != 0 || ev->data_len != ev->total_data_len) {
        return;
    }
    char topic[96];
    int tl = ev->topic_len < (int)sizeof(topic) - 1 ? ev->topic_len : (int)sizeof(topic) - 1;
    memcpy(topic, ev->topic, tl);
    topic[tl] = '\0';
    int64_t now = esp_timer_get_time();
    const int rp = (int)strlen(ROOMS_PREFIX), ip = (int)strlen("intellithings/");

    xSemaphoreTake(s_lock, portMAX_DELAY);
    if (strcmp(topic, TOPIC_SUMMARY) == 0) {
        take(ev->data, ev->data_len, "text", s_summary.text, TEXT_MAX, s_summary.ts, &s_summary.set);
        s_summary.at_us = now;
    } else if (strcmp(topic, TOPIC_STATUS) == 0) {
        take(ev->data, ev->data_len, "state", s_status.text, TEXT_MAX, s_status.ts, &s_status.set);
        s_status.at_us = now;
    } else if (strncmp(topic, ROOMS_PREFIX, rp) == 0 && ends_with(topic, tl, ROOMS_SUFFIX)) {
        // intellithings/ai/rooms/<room_key>/summary
        upsert(&s_rooms, topic + rp, tl - rp - (int)strlen(ROOMS_SUFFIX), ev->data, ev->data_len,
               now);
    } else if (ends_with(topic, tl, DISPLAY_SUFFIX)) {
        // intellithings/<node_id>/display
        upsert(&s_nodes, topic + ip, tl - ip - (int)strlen(DISPLAY_SUFFIX), ev->data, ev->data_len,
               now);
    }
    xSemaphoreGive(s_lock);
}

static void write_msg(jw_t *w, const char *key, const msg_t *m, const char *field, int64_t now)
{
    jw_key(w, false, key);
    if (!m->set) {
        jw_raw(w, "null");
        return;
    }
    jw_raw(w, "{\"");
    jw_raw(w, field);
    jw_raw(w, "\":");
    jw_str(w, m->text);
    jw_key(w, false, "ts");
    jw_str(w, m->ts);
    jw_key(w, false, "age_s");
    jw_num(w, (double)((now - m->at_us) / 1000000LL));
    jw_raw(w, "}");
}

static void write_list(jw_t *w, bool first, const char *name, const char *key_name,
                       const entry_t *e, int n, int64_t now)
{
    jw_key(w, first, name);
    jw_raw(w, "[");
    for (int i = 0; i < n; i++) {
        jw_raw(w, i ? ",{" : "{");
        jw_key(w, true, key_name);
        jw_str(w, e[i].key);
        jw_key(w, false, "text");
        jw_str(w, e[i].text);
        jw_key(w, false, "ts");
        jw_str(w, e[i].ts);
        jw_key(w, false, "age_s");
        jw_num(w, (double)((now - e[i].at_us) / 1000000LL));
        jw_raw(w, "}");
    }
    jw_raw(w, "]");
}

void ai_watch_write(jw_t *w)
{
    // Copied under the lock, written after it (the writer may be sending to a socket).
    static msg_t summary, status;
    static list_t rooms, nodes;
    xSemaphoreTake(s_copy_lock, portMAX_DELAY);
    xSemaphoreTake(s_lock, portMAX_DELAY);
    summary = s_summary;
    status = s_status;
    rooms = s_rooms;
    nodes = s_nodes;
    xSemaphoreGive(s_lock);

    int64_t now = esp_timer_get_time();
    jw_raw(w, "{");
    write_list(w, true, "rooms", "room", rooms.e, rooms.n, now);
    write_list(w, false, "nodes", "node", nodes.e, nodes.n, now);
    write_msg(w, "summary", &summary, "text", now);
    write_msg(w, "thinking", &status, "state", now);
    jw_raw(w, "}");
    xSemaphoreGive(s_copy_lock);
}
