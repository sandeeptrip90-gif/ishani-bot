import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["ISHANI_NO_DASHBOARD"] = "1"  # force: tests must never write live Mongo

import net_meter
import bot


def check(name, ok, extra=""):
    if not ok:
        raise AssertionError(f"{name}: {extra}")
    print("PASS ", name)


def test_counters():
    net_meter.reset()
    net_meter.record("telegram", bytes_out=1000, bytes_in=2000)
    net_meter.record("telegram", bytes_out=500, bytes_in=0)
    net_meter.record("mongo_state", bytes_out=3000)
    snap = net_meter.snapshot()
    check("telegram calls counted", snap["telegram"]["calls"] == 2, snap)
    check("telegram bytes counted", snap["telegram"]["bytes_out"] == 1500 and snap["telegram"]["bytes_in"] == 2000)
    check("mb rounding", snap["telegram"]["mb_total"] == 0.004, snap["telegram"])
    net_meter.reset()
    check("reset clears", net_meter.snapshot() == {"_ts": net_meter.snapshot().get("_ts")})


def test_bot_identity_cached():
    calls = {"n": 0}

    class FakeBot:
        # No fast-path id/username: forces the get_me() path under test.
        id = None
        username = ""

        async def get_me(self):
            calls["n"] += 1
            return SimpleNamespace(id=8380879763, username="IshaniSharmabot")

    original_app = bot.BOT_APP
    bot.BOT_APP = SimpleNamespace(bot=FakeBot())
    bot._BOT_IDENTITY_CACHE["id"] = None
    bot._BOT_IDENTITY_CACHE["at"] = 0.0
    try:
        id1, u1 = asyncio.run(bot._bot_identity())
        id2, u2 = asyncio.run(bot._bot_identity())
        check("identity fetched once", calls["n"] == 1, calls)
        check("identity values", id1 == id2 == 8380879763 and u1 == u2 == "IshaniSharmabot")
        check("username via cache", asyncio.run(bot._resolve_bot_username()) == "IshaniSharmabot")
    finally:
        bot.BOT_APP = original_app
        bot._BOT_IDENTITY_CACHE["id"] = None


def test_bot_loop_health_and_fast_fail():
    import asyncio as _aio
    original_app, original_loop = bot.BOT_APP, bot.BOT_LOOP
    try:
        bot.BOT_APP = None
        bot.BOT_LOOP = None
        check("no app => unhealthy", bot._bot_loop_healthy() is False)

        class FakeApp:
            class bot:
                id = 999
        bot.BOT_APP = FakeApp()
        closed_loop = _aio.new_event_loop()
        closed_loop.close()
        bot.BOT_LOOP = closed_loop
        check("closed loop => unhealthy", bot._bot_loop_healthy() is False)

        async def noop():
            return 42

        result = bot._run_bot_coro(noop(), timeout=5)
        check("dead loop fails fast (None, no hang)", result is None)
    finally:
        bot.BOT_APP, bot.BOT_LOOP = original_app, original_loop


def test_no_post_start_builder_crash():
    # Regression: PTB 22 ApplicationBuilder has NO post_start() — the old
    # code called it and crashed startup (Render: "Exited with status 1").
    from telegram.ext import ApplicationBuilder
    check("builder has no post_start (guard)", not hasattr(ApplicationBuilder(), "post_start"))
    src = Path(ROOT / "bot.py").read_text(encoding="utf-8")
    check("bot.py never calls .post_start(", ".post_start(" not in src)
    check("loop recapture tick registered", "_recapture_loop_tick" in src)


def main():
    test_counters()
    test_bot_identity_cached()
    test_bot_loop_health_and_fast_fail()
    test_no_post_start_builder_crash()
    print("ALL NET METER CHECKS PASSED")


if __name__ == "__main__":
    main()
