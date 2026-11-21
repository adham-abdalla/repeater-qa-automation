"""Automated regression tests for the repeater's channel access rules.
Each test is linked to a requirement in docs/REQUIREMENTS.md with @pytest.mark.req."""
import time
import pytest
from pyrepeater import Repeater, Result, SlotState

G, BUSY, TG, CC, TOUT, INV, PRE = (Result.GRANTED, Result.DENIED_BUSY, Result.DENIED_TALKGROUP,
                                   Result.DENIED_COLOR_CODE, Result.DENIED_TIMEOUT, Result.DENIED_INVALID, Result.PREEMPTED)


@pytest.fixture
def rpt():
    return Repeater()


@pytest.mark.req("REQ-01")
@pytest.mark.parametrize("slot,src,tg", [(0, 1001, 100), (3, 1001, 100), (1, 0, 100), (1, 1001, 0)])
def test_invalid_bursts_rejected(rpt, slot, src, tg):
    assert rpt.burst(slot, src, tg, 0) == INV
    assert rpt.state(1) == SlotState.IDLE


@pytest.mark.req("REQ-02")
def test_wrong_color_code_ignored(rpt):
    assert rpt.burst(1, 1001, 100, 0, cc=7) == CC
    assert rpt.state(1) == SlotState.IDLE
    assert rpt.burst(1, 1001, 100, 0) == G


@pytest.mark.req("REQ-03")
def test_slot_busy_for_other_radios_but_other_slot_free(rpt):
    rpt.burst(1, 1001, 100, 0)
    assert rpt.burst(1, 2002, 100, 60) == BUSY      # same talkgroup, different radio: one talker at a time
    assert rpt.burst(1, 2002, 200, 60) == BUSY
    assert rpt.burst(2, 2002, 200, 60) == G         # timeslot 2 is independent


@pytest.mark.req("REQ-04")
def test_talkgroup_allow_list_per_slot():
    r = Repeater(allowed={1: [100, 101], 2: [900]})
    assert r.burst(1, 1001, 101, 0) == G
    assert r.burst(1, 1002, 555, 0) == TG
    assert r.burst(2, 1003, 100, 0) == TG
    assert r.burst(2, 1003, 900, 0) == G


@pytest.mark.req("REQ-05")
def test_hang_time_reserves_slot_for_same_talkgroup(rpt):
    rpt.talk(1, 1001, 100, 0, 600)                  # call ends at about t=540
    rpt.tick(1000)
    assert rpt.state(1) == SlotState.HANG
    assert rpt.burst(1, 3003, 200, 1000) == BUSY    # other talkgroup must wait
    assert rpt.burst(1, 2002, 100, 1100) == G       # reply on the same talkgroup is allowed


@pytest.mark.req("REQ-05", "REQ-06")
@pytest.mark.parametrize("t,expected", [(540 + 3000 - 1, BUSY), (540 + 3000, G)])
def test_hang_time_boundary(rpt, t, expected):
    rpt.talk(1, 1001, 100, 0, 600)                  # last burst at t=540
    assert rpt.burst(1, 3003, 200, t) == expected   # boundary: exactly when hang time expires


@pytest.mark.req("REQ-06")
def test_call_ends_after_idle_gap_then_slot_frees(rpt):
    rpt.burst(1, 1001, 100, 0)
    rpt.tick(360)
    assert rpt.state(1) == SlotState.ACTIVE         # 360 ms gap is still the same call
    rpt.tick(361)
    assert rpt.state(1) == SlotState.HANG
    rpt.tick(3000)
    assert rpt.state(1) == SlotState.IDLE


@pytest.mark.req("REQ-07")
def test_timeout_timer_stops_long_transmission():
    r = Repeater(timeout_ms=1000)
    results = r.talk(1, 1001, 100, 0, 1500)
    assert all(x == G for x in results[:17])        # t = 0..960
    assert results[17] == TOUT                      # t = 1020 >= 1000 ms
    assert all(x == TOUT for x in results[18:])     # still keyed: stays blocked


@pytest.mark.req("REQ-07")
def test_timed_out_radio_must_unkey_before_talking_again():
    r = Repeater(timeout_ms=1000)
    r.talk(1, 1001, 100, 0, 1200)                   # last (blocked) burst at t=1140
    assert r.burst(1, 1001, 100, 1500) == TOUT      # 360 ms pause = still keyed (boundary, REQ-06)
    assert r.burst(1, 1001, 100, 1861) == G         # 361 ms pause = unkeyed, may talk again


@pytest.mark.req("REQ-08")
def test_emergency_call_preempts_normal_call(rpt):
    rpt.burst(1, 1001, 100, 0)
    assert rpt.burst(1, 9999, 911, 60, emergency=True) == PRE
    assert rpt.talkgroup(1) == 911
    assert rpt.burst(1, 1001, 100, 120) == BUSY     # original talker is now blocked


@pytest.mark.req("REQ-08")
def test_emergency_does_not_preempt_emergency(rpt):
    rpt.burst(1, 9999, 911, 0, emergency=True)
    assert rpt.burst(1, 8888, 912, 60, emergency=True) == BUSY


@pytest.mark.req("REQ-08", "REQ-05")
def test_emergency_overrides_hang_time(rpt):
    rpt.talk(1, 1001, 100, 0, 300)
    rpt.tick(1000)
    assert rpt.burst(1, 9999, 911, 1000, emergency=True) == G


@pytest.mark.req("REQ-09")
def test_statistics_and_event_log(rpt):
    rpt.burst(1, 1001, 100, 0)
    rpt.burst(1, 2002, 200, 10)
    rpt.burst(1, 1001, 100, 20, cc=9)
    assert (rpt.stat(G), rpt.stat(BUSY), rpt.stat(CC)) == (1, 1, 1)
    assert rpt.events() == [(0, 1, 1001, 100, "GRANTED"), (10, 1, 2002, 200, "DENIED_BUSY"), (20, 1, 1001, 100, "DENIED_COLOR_CODE")]


@pytest.mark.req("REQ-09")
def test_event_log_keeps_latest_64_in_order(rpt):
    for t in range(100):
        rpt.burst(2, 5000 + t, 300, t * 1000)
    ev = rpt.events()
    assert len(ev) == 64
    assert ev[0][0] == 36_000 and ev[-1][0] == 99_000
    assert [e[0] for e in ev] == sorted(e[0] for e in ev)


@pytest.mark.req("REQ-10")
def test_performance_100k_bursts_under_one_second(rpt):
    start = time.perf_counter()
    for i in range(100_000):
        rpt.burst(1 + i % 2, 1000 + i % 50, 100 + i % 5, i * 7)
    assert time.perf_counter() - start < 1.0
