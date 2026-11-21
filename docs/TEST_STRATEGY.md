# Test strategy

## 1. Scope and approach
Verify that the channel-access logic in `src/repeater.c` meets REQ-01 to REQ-10. Testing is **risk-based**: emergency priority (REQ-08) and the time-out timer (REQ-07) get the most cases, because failures there affect public safety.

| Level | Tool | What | When |
|---|---|---|---|
| C unit tests | `tests/test_repeater.c` + AddressSanitizer/UBSan | Core behaviour and memory safety (ring buffer wrap) | Every push (Linux) |
| Automated regression | pytest via a ctypes binding (`pyrepeater.py`) | One or more tests per requirement, including **boundary values** | Every push (Linux + Windows) |
| Data-driven scenarios | `tests/scenarios/*.csv` | Realistic traffic replayed burst by burst; new scenario = new coverage, no code | Every push |
| Performance | pytest timing | 100k bursts < 1 s | Every push |
| Field log review | `tools/log_analyzer.py` | Flags stuck microphones, misprogrammed radios, overloaded slots | On demand |

## 2. Test design techniques
- **Equivalence partitioning:** valid vs invalid slot, radio ID and talkgroup (REQ-01, parameterized).
- **Boundary values:** hang time expiring at 2,999 vs 3,000 ms; idle gap of 360 vs 361 ms; time-out at the 1,000 ms mark.
- **State transitions:** IDLE → ACTIVE → HANG → IDLE, plus timed-out and preempted paths.
- **Scenario testing:** a shift-change scenario mixing two slots, a wrong color code, an emergency preemption and hang time.

## 3. Traceability
Every test has `@pytest.mark.req("REQ-xx")`. `make report` runs the suite and `tools/traceability.py` generates [TRACEABILITY.md](TRACEABILITY.md), which shows coverage and pass/fail per requirement and flags any requirement with no tests.

## 4. Entry and exit criteria
- **Entry:** library builds with `-Wall -Wextra -Werror -pedantic`.
- **Exit:** all tests pass on Linux and Windows, all 10 requirements covered, no sanitizer errors.

## 5. Defect log

| ID | Found by | Description | Severity | Status |
|---|---|---|---|---|
| DEF-01 | `test_timed_out_radio_must_unkey_before_talking_again` | First version of the test expected a radio to be allowed back after a pause of exactly 360 ms. The code correctly treats 360 ms as the same transmission (REQ-06). Test fixed and turned into a two-sided boundary test (360 ms denied, 361 ms allowed). | Low (test defect) | Closed |
| DEF-02 | Code review of the ring buffer | Reading the log in order needs the oldest index `(head − count) mod size`; covered by the C wrap test and `test_event_log_keeps_latest_64_in_order` | — | Prevented |

## 6. How to run
```bash
make test                 # C unit tests + Python regression
./tools/run_regression.sh # Linux/macOS: everything + traceability report
cscript //nologo tools\run_regression.vbs   # Windows
```
