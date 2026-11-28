# Repeater QA Automation

[![Regression](https://github.com/adham-abdalla/repeater-qa-automation/actions/workflows/ci.yml/badge.svg)](https://github.com/adham-abdalla/repeater-qa-automation/actions/workflows/ci.yml)
![C11](https://img.shields.io/badge/C-C11-555)
![Python + pytest](https://img.shields.io/badge/tests-pytest-0a9edc)
![Linux + Windows](https://img.shields.io/badge/CI-Linux%20%7C%20Windows-2ea44f)

A test-automation project for the **channel-access logic of a two-slot digital radio repeater** (DMR-style TDMA). The logic is written in **C**, and it's verified by a **Python regression suite** in which every test is linked to a written requirement. A **traceability matrix** is generated automatically, and **CI runs on Linux and Windows**.

![Terminal output: regression run and field log analysis](docs/img/demo.webp)
<sub>Real output: the regression script (C unit tests under ASan/UBSan, pytest suite, traceability matrix) and the log analyzer on a 300-event simulated field log.</sub>

It follows the workflow of a product test team: **requirements → test scenarios → manual and automated tests → results analysis → defect reporting → productivity tools**.

## What the repeater does

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> ACTIVE: burst granted
    ACTIVE --> ACTIVE: same radio keeps talking
    ACTIVE --> HANG: no burst for >360 ms
    ACTIVE --> HANG: time-out timer (60 s)
    ACTIVE --> ACTIVE: emergency preempts
    HANG --> ACTIVE: same talkgroup replies, or emergency
    HANG --> IDLE: hang time (3 s) expires
```

Rules (full list in [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)): reject invalid bursts and the wrong color code; one talker per slot; a talkgroup allow-list per slot; hang time for replies; call end after 6 missed bursts; a time-out timer for stuck microphones; emergency preemption; and a fixed-size event log (ring buffer) with statistics.

## What's in the box

| Part | File | Purpose |
|---|---|---|
| **C module** | `src/repeater.c/.h` | Channel access state machine, statistics, O(1) ring-buffer event log; exported as a shared library (`.so` / `.dll`) |
| **C unit tests** | `tests/test_repeater.c` | Run with **AddressSanitizer + UndefinedBehaviorSanitizer** in CI |
| **Python binding** | `pyrepeater.py` | ctypes wrapper so tests can drive the C library |
| **Regression suite** | `tests/test_channel_access.py` | 19 tests (incl. parameterized boundary cases), each tagged `@pytest.mark.req("REQ-xx")` |
| **Data-driven scenarios** | `tests/scenarios/*.csv` | Real-looking traffic replayed burst by burst; add a CSV to add coverage |
| **Traceability** | `tools/traceability.py` → [docs/TRACEABILITY.md](docs/TRACEABILITY.md) | Requirement → tests → pass/fail, flags uncovered requirements |
| **Productivity tool** | `tools/log_analyzer.py` | Turns a raw repeater event log into a health report with action items (stuck mic, misprogrammed radio, overloaded slot) |
| **Launchers** | `tools/run_regression.sh`, `tools/run_regression.vbs` | One-command regression on Linux/macOS (Bash) and Windows (**VBScript**) |
| **Docs** | [docs/TEST_STRATEGY.md](docs/TEST_STRATEGY.md) | Approach, test design techniques, entry/exit criteria, defect log |

## Results

**20/20 tests passing · 10/10 requirements covered · no sanitizer errors · Linux and Windows**

Example log analyzer output:
```
Events: 300 over 122 s · granted 95 (32%) · denied 197 (66%) · preemptions 8
Action items:
  - Color code denials above 1% (7): check for a misprogrammed radio or interference.
  - Radio 1003 was blocked as busy 50 times: consider moving its talkgroup to the quieter slot.
```

A real defect story is in the defect log: the first version of a time-out test expected a radio to be allowed back after a pause of exactly 360 ms. The code was right (360 ms is still the same transmission), so the test was fixed and turned into a two-sided boundary test.

## Run it

```bash
pip install pytest
make test                    # C unit tests + Python regression
make report                  # + regenerate docs/TRACEABILITY.md
python tools/log_analyzer.py --simulate 300 build/field-log.csv   # sample traffic
python tools/log_analyzer.py build/field-log.csv
```
Windows: `cscript //nologo tools\run_regression.vbs` (needs MinGW gcc and Python).

## Data structures and complexity

| Operation | Structure | Complexity |
|---|---|---|
| Process a burst | Fixed array of 2 slot records | O(1) (plus O(k) talkgroup allow-list scan, k ≤ 16) |
| Log an event | Ring buffer, 64 entries | O(1), no memory allocation |
| Read log in order | Ring buffer index math `(head − count + i) mod 64` | O(1) per entry |
| Statistics | Counter array indexed by result | O(1) |

No dynamic memory is used anywhere in the C module, which suits embedded firmware.

## Skills demonstrated
Test strategy and test design (equivalence partitioning, boundary values, state transitions) · automated regression scripting · requirements traceability · C (C11, sanitizers, shared libraries) · Python (pytest, ctypes) · Bash and VBScript · Linux and Windows CI · data structures and complexity analysis · defect reporting

---
Built by **Adham Abdalla** · [GitHub](https://github.com/adham-abdalla) · MIT License
