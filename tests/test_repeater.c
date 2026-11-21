/* Minimal C unit tests for repeater.c (no framework needed). Run: make test-c */
#include <stdio.h>
#include "repeater.h"

static int failures = 0, checks = 0;
#define CHECK(cond) do { checks++; if (!(cond)) { failures++; printf("FAIL %s:%d  %s\n", __FILE__, __LINE__, #cond); } } while (0)

static void test_grant_and_continue(void) {
    repeater_t r; rpt_init(&r, NULL);
    CHECK(rpt_rx_burst(&r, 1, 1001, 100, 1, 0, 0) == RPT_GRANTED);
    CHECK(rpt_rx_burst(&r, 1, 1001, 100, 1, 0, 60) == RPT_GRANTED);
    CHECK(rpt_slot_state(&r, 1) == SLOT_ACTIVE);
    CHECK(rpt_slot_talkgroup(&r, 1) == 100);
}

static void test_busy_and_other_slot(void) {
    repeater_t r; rpt_init(&r, NULL);
    rpt_rx_burst(&r, 1, 1001, 100, 1, 0, 0);
    CHECK(rpt_rx_burst(&r, 1, 2002, 200, 1, 0, 30) == RPT_DENIED_BUSY);
    CHECK(rpt_rx_burst(&r, 2, 2002, 200, 1, 0, 30) == RPT_GRANTED);   /* other slot is free */
}

static void test_ring_buffer_wraps(void) {
    repeater_t r; rpt_init(&r, NULL);
    for (uint32_t i = 0; i < RPT_LOG_SIZE + 10; i++) rpt_rx_burst(&r, 3, 1, 1, 1, 0, i); /* invalid slot */
    CHECK(rpt_log_count(&r) == RPT_LOG_SIZE);
    rpt_event_t e;
    CHECK(rpt_log_get(&r, 0, &e) == 0 && e.time_ms == 10);             /* oldest kept entry */
    CHECK(rpt_log_get(&r, RPT_LOG_SIZE - 1, &e) == 0 && e.time_ms == RPT_LOG_SIZE + 9);
    CHECK(rpt_log_get(&r, RPT_LOG_SIZE, &e) == -1);
}

static void test_names(void) {
    CHECK(rpt_result_name(RPT_PREEMPTED)[0] == 'P');
    CHECK(rpt_result_name((rpt_result_t)99)[0] == 'U');
}

int main(void) {
    test_grant_and_continue();
    test_busy_and_other_slot();
    test_ring_buffer_wraps();
    test_names();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
