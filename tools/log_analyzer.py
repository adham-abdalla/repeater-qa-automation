"""Repeater log analyzer: turns a raw event log into a short health report.

Usage:
  python tools/log_analyzer.py --simulate 300 build/field-log.csv   # create a realistic sample log
  python tools/log_analyzer.py build/field-log.csv                  # analyze a log
Log format (CSV): time_ms,slot,src_id,talkgroup,result
"""
import csv
import random
import sys
from collections import Counter, defaultdict


def simulate(n, path, seed=7):
    """Generates traffic through the real C library and writes its event log."""
    sys.path.insert(0, ".")
    from pyrepeater import Repeater
    rng = random.Random(seed)
    r = Repeater(timeout_ms=30_000)
    t, rows = 0, []
    for _ in range(n):
        t += rng.choice([60, 60, 60, 120, 400, 2000])
        slot = rng.choice([1, 1, 2])
        src = rng.choice([1001, 1002, 1003, 2001, 2002, 4001])
        tg = {1001: 100, 1002: 100, 1003: 300, 2001: 200, 2002: 200, 4001: 911}[src]
        cc = 1 if rng.random() > 0.02 else 3
        res = r.burst(slot, src, tg, t, emergency=(src == 4001), cc=cc)
        rows.append((t, slot, src, tg, res.name))
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_ms", "slot", "src_id", "talkgroup", "result"])
        w.writerows(rows)
    print(f"Wrote {len(rows)} events to {path}")


def analyze(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return "Log is empty."
    results = Counter(r["result"] for r in rows)
    denied = {k: v for k, v in results.items() if k.startswith("DENIED")}
    by_tg = Counter(r["talkgroup"] for r in rows if r["result"] in ("GRANTED", "PREEMPTED"))
    busy_by_radio = Counter(r["src_id"] for r in rows if r["result"] == "DENIED_BUSY")
    timeouts = Counter(r["src_id"] for r in rows if r["result"] == "DENIED_TIMEOUT")
    per_slot = defaultdict(Counter)
    for r in rows:
        per_slot[r["slot"]][r["result"]] += 1
    span_s = (int(rows[-1]["time_ms"]) - int(rows[0]["time_ms"])) / 1000 or 1
    total = len(rows)

    out = [f"Repeater log report: {path}",
           f"Events: {total} over {span_s:.0f} s · granted {results['GRANTED']} ({results['GRANTED'] / total:.0%})"
           f" · denied {sum(denied.values())} ({sum(denied.values()) / total:.0%}) · preemptions {results['PREEMPTED']}",
           "", "Denials by reason:"]
    out += [f"  {k:<20} {v:>6}" for k, v in sorted(denied.items(), key=lambda x: -x[1])] or ["  none"]
    out += ["", "Busiest talkgroups (granted bursts):"] + [f"  TG {tg:<6} {n:>6}" for tg, n in by_tg.most_common(5)]
    out += ["", "Per slot:"] + [f"  Slot {s}: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items())) for s, c in sorted(per_slot.items())]
    flags = []
    if results["DENIED_COLOR_CODE"] / total > 0.01:
        flags.append(f"Color code denials above 1% ({results['DENIED_COLOR_CODE']}): check for a misprogrammed radio or interference.")
    for radio, n in timeouts.items():
        flags.append(f"Radio {radio} hit the time-out timer {n} times: possible stuck microphone.")
    if busy_by_radio:
        radio, n = busy_by_radio.most_common(1)[0]
        flags.append(f"Radio {radio} was blocked as busy {n} times: consider moving its talkgroup to the quieter slot.")
    out += ["", "Action items:"] + ([f"  - {f}" for f in flags] or ["  - none"])
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--simulate":
        simulate(int(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) == 2:
        print(analyze(sys.argv[1]))
    else:
        print(__doc__)
        sys.exit(2)
