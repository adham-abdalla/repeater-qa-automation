/*
 * repeater.h - channel access logic for a simulated two-slot digital radio repeater.
 *
 * A DMR-style repeater carries two independent voice calls at once (TDMA timeslot 1 and 2).
 * This module decides which radio bursts are repeated, following the rules in docs/REQUIREMENTS.md.
 */
#ifndef REPEATER_H
#define REPEATER_H

#include <stdint.h>

#ifdef _WIN32
#define RPT_API __declspec(dllexport)
#else
#define RPT_API
#endif

#define RPT_SLOTS 2
#define RPT_MAX_TALKGROUPS 16
#define RPT_LOG_SIZE 64          /* event log ring buffer capacity */

typedef enum {
    RPT_GRANTED = 0,             /* burst repeated (new call or continuation) */
    RPT_DENIED_BUSY = 1,         /* slot carrying another call */
    RPT_DENIED_COLOR_CODE = 2,   /* wrong color code: not for this repeater */
    RPT_DENIED_TALKGROUP = 3,    /* talkgroup not allowed on this slot */
    RPT_DENIED_TIMEOUT = 4,      /* transmitter exceeded the time-out timer */
    RPT_DENIED_INVALID = 5,      /* bad slot number or radio id */
    RPT_PREEMPTED = 6            /* emergency call took over the slot */
} rpt_result_t;

typedef enum { SLOT_IDLE = 0, SLOT_ACTIVE = 1, SLOT_HANG = 2 } rpt_slot_state_t;

typedef struct {
    uint8_t  color_code;                  /* 0..15 */
    uint32_t hang_ms;                     /* slot reserved for the talkgroup after a call ends */
    uint32_t timeout_ms;                  /* time-out timer: max continuous transmission */
    uint32_t idle_gap_ms;                 /* silence after which a call is considered ended */
    uint32_t allowed_tg[RPT_SLOTS][RPT_MAX_TALKGROUPS]; /* 0 terminates the list; empty list = any */
} rpt_config_t;

typedef struct {
    rpt_slot_state_t state;
    uint32_t talkgroup;
    uint32_t src_id;
    uint8_t  emergency;
    uint32_t call_start_ms;
    uint32_t last_burst_ms;
    uint32_t hang_until_ms;
    uint32_t timed_out_src;               /* radio that hit the time-out timer (must unkey) */
} rpt_slot_t;

typedef struct {
    uint32_t time_ms;
    uint8_t  slot;
    uint32_t src_id;
    uint32_t talkgroup;
    uint8_t  result;
} rpt_event_t;

typedef struct {
    rpt_config_t cfg;
    rpt_slot_t slot[RPT_SLOTS];
    uint32_t stats[7];                    /* count per rpt_result_t */
    rpt_event_t log[RPT_LOG_SIZE];        /* ring buffer: oldest entries overwritten */
    uint32_t log_head;                    /* next write position */
    uint32_t log_count;                   /* entries stored (<= RPT_LOG_SIZE) */
} repeater_t;

RPT_API void rpt_default_config(rpt_config_t *cfg);
RPT_API void rpt_init(repeater_t *r, const rpt_config_t *cfg);
RPT_API rpt_result_t rpt_rx_burst(repeater_t *r, uint8_t slot, uint32_t src_id, uint32_t talkgroup,
                                  uint8_t color_code, uint8_t emergency, uint32_t now_ms);
RPT_API void rpt_tick(repeater_t *r, uint32_t now_ms);
RPT_API rpt_slot_state_t rpt_slot_state(const repeater_t *r, uint8_t slot);
RPT_API uint32_t rpt_slot_talkgroup(const repeater_t *r, uint8_t slot);
RPT_API uint32_t rpt_stat(const repeater_t *r, rpt_result_t result);
RPT_API uint32_t rpt_log_count(const repeater_t *r);
RPT_API int rpt_log_get(const repeater_t *r, uint32_t i, rpt_event_t *out); /* i = 0 is the oldest */
RPT_API uint32_t rpt_sizeof(void);
RPT_API const char *rpt_result_name(rpt_result_t result);

#endif
