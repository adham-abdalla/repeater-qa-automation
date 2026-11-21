"""Python binding for the C repeater library (ctypes), used by the regression tests."""
import ctypes
import os
import sys
from enum import IntEnum
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIB_NAME = "repeater.dll" if sys.platform == "win32" else "librepeater.so"


class Result(IntEnum):
    GRANTED = 0
    DENIED_BUSY = 1
    DENIED_COLOR_CODE = 2
    DENIED_TALKGROUP = 3
    DENIED_TIMEOUT = 4
    DENIED_INVALID = 5
    PREEMPTED = 6


class SlotState(IntEnum):
    IDLE = 0
    ACTIVE = 1
    HANG = 2


SLOTS, MAX_TG = 2, 16


class Config(ctypes.Structure):
    _fields_ = [("color_code", ctypes.c_uint8), ("hang_ms", ctypes.c_uint32), ("timeout_ms", ctypes.c_uint32),
                ("idle_gap_ms", ctypes.c_uint32), ("allowed_tg", (ctypes.c_uint32 * MAX_TG) * SLOTS)]


class Event(ctypes.Structure):
    _fields_ = [("time_ms", ctypes.c_uint32), ("slot", ctypes.c_uint8), ("src_id", ctypes.c_uint32),
                ("talkgroup", ctypes.c_uint32), ("result", ctypes.c_uint8)]


def _load():
    path = Path(os.environ.get("REPEATER_LIB", ROOT / "build" / LIB_NAME))
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Build it first with: make lib")
    lib = ctypes.CDLL(str(path))
    lib.rpt_sizeof.restype = ctypes.c_uint32
    lib.rpt_rx_burst.argtypes = [ctypes.c_void_p, ctypes.c_uint8, ctypes.c_uint32, ctypes.c_uint32,
                                 ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint32]
    lib.rpt_tick.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    lib.rpt_slot_state.argtypes = [ctypes.c_void_p, ctypes.c_uint8]
    lib.rpt_slot_talkgroup.argtypes = [ctypes.c_void_p, ctypes.c_uint8]
    lib.rpt_slot_talkgroup.restype = ctypes.c_uint32
    lib.rpt_stat.argtypes = [ctypes.c_void_p, ctypes.c_int]
    lib.rpt_stat.restype = ctypes.c_uint32
    lib.rpt_log_count.argtypes = [ctypes.c_void_p]
    lib.rpt_log_count.restype = ctypes.c_uint32
    lib.rpt_log_get.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(Event)]
    lib.rpt_init.argtypes = [ctypes.c_void_p, ctypes.POINTER(Config)]
    lib.rpt_default_config.argtypes = [ctypes.POINTER(Config)]
    lib.rpt_result_name.restype = ctypes.c_char_p
    return lib


_lib = None


def lib():
    global _lib
    if _lib is None:
        _lib = _load()
    return _lib


class Repeater:
    """Thin object wrapper. Times are in milliseconds."""

    def __init__(self, color_code=1, hang_ms=3000, timeout_ms=60000, idle_gap_ms=360, allowed=None):
        cfg = Config()
        lib().rpt_default_config(ctypes.byref(cfg))
        cfg.color_code, cfg.hang_ms, cfg.timeout_ms, cfg.idle_gap_ms = color_code, hang_ms, timeout_ms, idle_gap_ms
        for slot, groups in (allowed or {}).items():
            for i, tg in enumerate(groups):
                cfg.allowed_tg[slot - 1][i] = tg
        self._buf = ctypes.create_string_buffer(lib().rpt_sizeof())
        lib().rpt_init(self._buf, ctypes.byref(cfg))
        self.cc = color_code

    def burst(self, slot, src, tg, t, emergency=False, cc=None):
        return Result(lib().rpt_rx_burst(self._buf, slot, src, tg, self.cc if cc is None else cc, int(emergency), t))

    def talk(self, slot, src, tg, start, duration_ms, step=60, emergency=False):
        """Sends a burst every 60 ms (one voice frame) and returns the list of results."""
        return [self.burst(slot, src, tg, t, emergency) for t in range(start, start + duration_ms, step)]

    def tick(self, t):
        lib().rpt_tick(self._buf, t)

    def state(self, slot):
        return SlotState(lib().rpt_slot_state(self._buf, slot))

    def talkgroup(self, slot):
        return lib().rpt_slot_talkgroup(self._buf, slot)

    def stat(self, result):
        return lib().rpt_stat(self._buf, int(result))

    def events(self):
        out, e = [], Event()
        for i in range(lib().rpt_log_count(self._buf)):
            lib().rpt_log_get(self._buf, i, ctypes.byref(e))
            out.append((e.time_ms, e.slot, e.src_id, e.talkgroup, Result(e.result).name))
        return out
