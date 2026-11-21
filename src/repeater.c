/* repeater.c - see repeater.h. Requirement IDs refer to docs/REQUIREMENTS.md. */
#include "repeater.h"
#include <string.h>

static const char *RESULT_NAMES[] = {
    "GRANTED", "DENIED_BUSY", "DENIED_COLOR_CODE", "DENIED_TALKGROUP",
    "DENIED_TIMEOUT", "DENIED_INVALID", "PREEMPTED"
};

void rpt_default_config(rpt_config_t *cfg) {
    memset(cfg, 0, sizeof *cfg);
    cfg->color_code = 1;
    cfg->hang_ms = 3000;
    cfg->timeout_ms = 60000;
    cfg->idle_gap_ms = 360;     /* six missed 60 ms bursts */
}

void rpt_init(repeater_t *r, const rpt_config_t *cfg) {
    memset(r, 0, sizeof *r);
    if (cfg) r->cfg = *cfg; else rpt_default_config(&r->cfg);
}

/* Ring buffer: O(1) append, oldest entry overwritten when full (REQ-09). */
static void log_event(repeater_t *r, uint8_t slot, uint32_t src, uint32_t tg, rpt_result_t res, uint32_t now) {
    rpt_event_t *e = &r->log[r->log_head];
    e->time_ms = now; e->slot = slot; e->src_id = src; e->talkgroup = tg; e->result = (uint8_t)res;
    r->log_head = (r->log_head + 1) % RPT_LOG_SIZE;
    if (r->log_count < RPT_LOG_SIZE) r->log_count++;
}

static rpt_result_t finish(repeater_t *r, uint8_t slot, uint32_t src, uint32_t tg, rpt_result_t res, uint32_t now) {
    r->stats[res]++;
    log_event(r, slot, src, tg, res, now);
    return res;
}

static int talkgroup_allowed(const rpt_config_t *cfg, uint8_t slot, uint32_t tg) {
    const uint32_t *list = cfg->allowed_tg[slot - 1];
    if (list[0] == 0) return 1;                      /* empty list: any talkgroup (REQ-04) */
    for (int i = 0; i < RPT_MAX_TALKGROUPS && list[i]; i++)
        if (list[i] == tg) return 1;
    return 0;
}

/* Moves slots from ACTIVE -> HANG -> IDLE as time passes (REQ-05, REQ-06). */
void rpt_tick(repeater_t *r, uint32_t now) {
    for (int i = 0; i < RPT_SLOTS; i++) {
        rpt_slot_t *s = &r->slot[i];
        if (s->state == SLOT_ACTIVE && now - s->last_burst_ms > r->cfg.idle_gap_ms) {
            s->state = SLOT_HANG;
            s->hang_until_ms = s->last_burst_ms + r->cfg.hang_ms;
        }
        if (s->state == SLOT_HANG && (int32_t)(now - s->hang_until_ms) >= 0) {
            uint32_t timed_out = s->timed_out_src;
            memset(s, 0, sizeof *s);
            s->timed_out_src = timed_out;
        }
    }
}

rpt_result_t rpt_rx_burst(repeater_t *r, uint8_t slot, uint32_t src, uint32_t tg,
                          uint8_t cc, uint8_t emergency, uint32_t now) {
    if (slot < 1 || slot > RPT_SLOTS || src == 0 || tg == 0)               /* REQ-01 */
        return finish(r, slot, src, tg, RPT_DENIED_INVALID, now);
    if (cc != r->cfg.color_code)                                           /* REQ-02 */
        return finish(r, slot, src, tg, RPT_DENIED_COLOR_CODE, now);
    if (!talkgroup_allowed(&r->cfg, slot, tg))                             /* REQ-04 */
        return finish(r, slot, src, tg, RPT_DENIED_TALKGROUP, now);

    rpt_tick(r, now);
    rpt_slot_t *s = &r->slot[slot - 1];

    /* REQ-07: a radio stopped by the time-out timer must unkey (pause) before it can talk again. */
    if (s->timed_out_src == src) {
        if (now - s->last_burst_ms <= r->cfg.idle_gap_ms) {
            s->last_burst_ms = now;
            return finish(r, slot, src, tg, RPT_DENIED_TIMEOUT, now);
        }
        s->timed_out_src = 0;
    }

    if (s->state == SLOT_ACTIVE) {
        if (s->src_id == src && s->talkgroup == tg) {                      /* continuation */
            if (now - s->call_start_ms >= r->cfg.timeout_ms) {             /* REQ-07 */
                s->timed_out_src = src;
                s->state = SLOT_HANG;
                s->hang_until_ms = now + r->cfg.hang_ms;
                s->last_burst_ms = now;
                return finish(r, slot, src, tg, RPT_DENIED_TIMEOUT, now);
            }
            s->last_burst_ms = now;
            return finish(r, slot, src, tg, RPT_GRANTED, now);
        }
        if (emergency && !s->emergency) {                                  /* REQ-08 */
            s->src_id = src; s->talkgroup = tg; s->emergency = 1;
            s->call_start_ms = now; s->last_burst_ms = now;
            return finish(r, slot, src, tg, RPT_PREEMPTED, now);
        }
        return finish(r, slot, src, tg, RPT_DENIED_BUSY, now);             /* REQ-03 */
    }

    if (s->state == SLOT_HANG && s->talkgroup != tg && !emergency)         /* REQ-05 */
        return finish(r, slot, src, tg, RPT_DENIED_BUSY, now);

    /* Idle, or hang time for the same talkgroup: start a new call. */
    s->state = SLOT_ACTIVE;
    s->src_id = src; s->talkgroup = tg; s->emergency = emergency ? 1 : 0;
    s->call_start_ms = now; s->last_burst_ms = now; s->hang_until_ms = 0;
    return finish(r, slot, src, tg, RPT_GRANTED, now);
}

rpt_slot_state_t rpt_slot_state(const repeater_t *r, uint8_t slot) {
    return (slot >= 1 && slot <= RPT_SLOTS) ? r->slot[slot - 1].state : SLOT_IDLE;
}
uint32_t rpt_slot_talkgroup(const repeater_t *r, uint8_t slot) {
    return (slot >= 1 && slot <= RPT_SLOTS) ? r->slot[slot - 1].talkgroup : 0;
}
uint32_t rpt_stat(const repeater_t *r, rpt_result_t res) { return (unsigned)res < 7 ? r->stats[res] : 0; }
uint32_t rpt_log_count(const repeater_t *r) { return r->log_count; }
int rpt_log_get(const repeater_t *r, uint32_t i, rpt_event_t *out) {
    if (i >= r->log_count) return -1;
    uint32_t oldest = (r->log_head + RPT_LOG_SIZE - r->log_count) % RPT_LOG_SIZE;
    *out = r->log[(oldest + i) % RPT_LOG_SIZE];
    return 0;
}
uint32_t rpt_sizeof(void) { return (uint32_t)sizeof(repeater_t); }
const char *rpt_result_name(rpt_result_t res) { return (unsigned)res < 7 ? RESULT_NAMES[res] : "UNKNOWN"; }
