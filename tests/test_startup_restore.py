import os
import sys
import tempfile
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["ISHANI_NO_DASHBOARD"] = "1"  # force: tests must never write live Mongo

import bot


def check(name, ok, extra=""):
    if not ok:
        raise AssertionError(f"{name}: {extra}")
    print("PASS ", name)


def test_startup_retries_until_mongo_data():
    # Simulate Atlas timing out twice, then succeeding with the FULL state.
    # The bot must end up with the full 133-started state, not the mirror.
    full_users = {str(2000 + i): {"user_id": 2000 + i, "first_name": f"U{i}", "started_bot": True, "message_count": 3} for i in range(133)}
    full_state = {"users": full_users, "groups": {}, "owners": {}}
    calls = {"n": 0}

    def flaky_load(key):
        calls["n"] += 1
        if calls["n"] <= 2:
            return None  # timeouts
        return json.loads(json.dumps(full_state))

    original_enabled = bot.mongo_store.enabled
    original_load = bot.mongo_store.load_state
    original_sleep = bot._time.sleep
    bot.mongo_store.enabled = lambda: True
    bot.mongo_store.load_state = flaky_load
    bot._time.sleep = lambda s: None  # no real waiting in tests
    try:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "data.json"
            path.write_text(json.dumps({"users": {"1": {"user_id": 1, "started_bot": True}}}), encoding="utf-8")
            dm = bot.DataManager(str(path))
            started = sum(1 for u in dm.data.get("users", {}).values() if isinstance(u, dict) and u.get("started_bot"))
            check("retried until Mongo state loaded", calls["n"] >= 3, calls)
            check("all 133 started restored", started >= 133, started)
            check("loaded_from_mongo flag set", dm._loaded_from_mongo is True)
    finally:
        bot.mongo_store.enabled = original_enabled
        bot.mongo_store.load_state = original_load
        bot._time.sleep = original_sleep


def test_recovery_loop_restores_after_startup_miss():
    # Startup load misses (all retries fail -> mirror state with 2 users),
    # then the background recovery loop loads the full 133-started state.
    import threading, time as _t
    full_users = {str(3000 + i): {"user_id": 3000 + i, "first_name": f"U{i}", "started_bot": True, "message_count": 2} for i in range(133)}
    full_state = {"users": full_users, "groups": {}, "owners": {}}
    calls = {"n": 0}

    def flaky(key):
        calls["n"] += 1
        if calls["n"] <= 10:
            return None
        return json.loads(json.dumps(full_state))

    original_enabled = bot.mongo_store.enabled
    original_load = bot.mongo_store.load_state
    original_sleep = bot._time.sleep
    bot.mongo_store.enabled = lambda: True
    bot.mongo_store.load_state = flaky
    bot._time.sleep = lambda s: None
    try:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "data.json"
            path.write_text(json.dumps({"users": {"1": {"user_id": 1, "started_bot": True}}}), encoding="utf-8")
            dm = bot.DataManager(str(path))
            # Startup exhausted its retries (10 misses) -> may still be on mirror.
            dm.start_mongo_recovery()
            deadline = _t.time() + 10
            while _t.time() < deadline and not dm._loaded_from_mongo:
                _t.sleep(0.05)
            started = sum(1 for u in dm.data.get("users", {}).values() if isinstance(u, dict) and u.get("started_bot"))
            check("recovery loop restored 133 started", started >= 133, started)
            check("recovery set loaded_from_mongo", dm._loaded_from_mongo is True)
    finally:
        bot.mongo_store.enabled = original_enabled
        bot.mongo_store.load_state = original_load
        bot._time.sleep = original_sleep


def main():
    test_startup_retries_until_mongo_data()
    test_recovery_loop_restores_after_startup_miss()
    print("ALL STARTUP RESTORE CHECKS PASSED")


if __name__ == "__main__":
    main()
