# Requirements: repeater channel access

The repeater has **two timeslots** (TDMA, as in DMR Tier II). Each slot carries one call at a time. Radios send a voice burst every 60 ms while transmitting. These requirements were written first, then turned into test scenarios (see [TEST_STRATEGY.md](TEST_STRATEGY.md)).

| ID | Requirement | Acceptance criteria |
|---|---|---|
| REQ-01 | Reject invalid bursts | Slot must be 1 or 2; radio ID and talkgroup must be non-zero; invalid bursts never change slot state |
| REQ-02 | Color code filtering | Bursts with a color code different from the repeater's are ignored (they belong to another repeater) |
| REQ-03 | One talker per slot | While a call is active, any other radio on that slot is denied (busy); the other slot is independent |
| REQ-04 | Talkgroup allow-list | Each slot can restrict which talkgroups it repeats; an empty list allows any talkgroup |
| REQ-05 | Hang time | After a call ends, the slot is reserved for the same talkgroup for the hang time (default 3,000 ms) so replies get through; other talkgroups wait |
| REQ-06 | End of call | A call ends when no burst arrives for more than the idle gap (360 ms = six missed bursts); a gap of exactly 360 ms is the same call |
| REQ-07 | Time-out timer | A continuous transmission longer than the time-out (default 60 s) is cut; the radio must unkey before it can transmit again |
| REQ-08 | Emergency priority | An emergency call preempts a normal call and overrides hang time; an emergency call is never preempted by another emergency |
| REQ-09 | Event log and statistics | Every decision is counted by result; the last 64 events are kept in order in a fixed-size ring buffer |
| REQ-10 | Performance | The logic handles 100,000 bursts in under one second (through the Python test binding) |
