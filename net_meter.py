"""Lightweight outbound byte counters per destination (stdlib only).

Counters are process-lifetime cumulative (calls + bytes in/out). Read them
via GET /api/netstats (master only) or net_meter.snapshot(). They answer
"who is talking, how much" with numbers instead of guesses. When
ISHANI_NET_LOG=1, a one-line summary is logged every 15 minutes.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any, Dict

_lock = threading.Lock()
_stats: Dict[str, Dict[str, int]] = {}


def _bucket(dest: str) -> Dict[str, int]:
    return _stats.setdefault(dest, {"calls": 0, "bytes_out": 0, "bytes_in": 0})


def record(dest: str, bytes_out: int = 0, bytes_in: int = 0, calls: int = 1) -> None:
    with _lock:
        b = _stats.setdefault(dest, {"calls": 0, "bytes_out": 0, "bytes_in": 0})
        b["calls"] += int(calls)
        b["bytes_out"] += int(bytes_out)
        b["bytes_in"] += int(bytes_in)


def snapshot() -> Dict[str, Dict[str, int]]:
    with _lock:
        out = {k: dict(v) for k, v in _stats.items()}
    now = time.time()
    return {
        dest: {
            **v,
            "mb_out": round(v["bytes_out"] / 1_000_000, 3),
            "mb_in": round(v["bytes_in"] / 1_000_000, 3),
            "mb_total": round((v["bytes_out"] + v["bytes_in"]) / 1_000_000, 3),
        } for dest, v in out.items()
    } | {"_ts": int(now)}


def reset() -> None:
    with _lock:
        _stats.clear()


def fmt(dest: str, v: Dict[str, int]) -> str:
    return (f"{dest}: calls={v['calls']} out={v['bytes_out']/1e6:.2f}MB "
            f"in={v['bytes_in']/1e6:.2f}MB")


def log_loop(interval_s: float = 900.0) -> None:
    """Optional periodic one-line summary (ISHANI_NET_LOG=1)."""
    if os.environ.get("ISHANI_NET_LOG", "").strip() != "1":
        return
    import threading as _th

    def _run() -> None:
        while True:
            _th.Event().wait(interval_s)
            snap = snapshot()
            snap.pop("_ts", None)
            if snap:
                print("📊 netstats " + " | ".join(fmt(k, v) for k, v in sorted(snap.items())), flush=True)

    _th.Thread(target=_run, name="netstats-log", daemon=True).start()
