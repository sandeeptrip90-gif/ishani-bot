import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["ISHANI_NO_DASHBOARD"] = "1"  # force: tests must never write live Mongo

import bot


def check(name, ok, extra=""):
    if not ok:
        raise AssertionError(f"{name}: {extra}")
    print("PASS ", name)


class FakeBot:
    id = 999
    username = "IshaniSharmabot"
    send_calls = 0

    async def get_me(self):
        return SimpleNamespace(id=999, username="IshaniSharmabot")

    async def send_message(self, chat_id, text, parse_mode=None, reply_markup=None):
        FakeBot.send_calls += 1
        return SimpleNamespace(message_id=8000 + FakeBot.send_calls)


def test_tagall_background_job_completes():
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "data.json"
        path.write_text(json.dumps({"users": {}}), encoding="utf-8")
        dm = bot.DataManager(str(path))
        dm.CHAT_DIR = Path(td) / "chats"
        member_ids = [str(1000 + i) for i in range(300)]
        dm.data["groups"] = {"-100777": {
            "group_id": -100777, "business": {"name": "Big Group"}, "settings": {},
            "member_ids": member_ids,
            "known_members": {str(1000 + i): {"id": 1000 + i, "first_name": f"M{i}", "username": "", "is_bot": False} for i in range(300)},
        }}
        original_dm, original_app, original_loop = bot.dm, bot.BOT_APP, bot.BOT_LOOP
        original_save = dm.save
        dm.save = lambda: None  # no disk writes in test
        bot.dm = dm
        bot.BOT_APP = SimpleNamespace(bot=FakeBot())
        if hasattr(bot, "_BOT_IDENTITY_CACHE"):
            bot._BOT_IDENTITY_CACHE.update({"id": None, "username": "", "at": 0.0})

        async def runner():
            bot_id, _ = await bot._bot_identity()
            loop = asyncio.get_running_loop()
            bot.BOT_LOOP = loop
            return loop

        loop = asyncio.new_event_loop()
        bot.BOT_LOOP = loop

        def run_in_loop():
            bot.BOT_LOOP = loop
            asyncio.set_event_loop(loop)
            loop.run_until_complete(asyncio.sleep(0))

        thread_loop = loop
        if hasattr(bot, "_BOT_IDENTITY_CACHE"):
            bot._BOT_IDENTITY_CACHE.update({"id": 999, "username": "IshaniSharmabot", "at": bot._time.monotonic()})

        import threading
        def _serve():
            asyncio.set_event_loop(thread_loop)
            thread_loop.run_forever()

        t = threading.Thread(target=_serve, daemon=True)
        t.start()
        try:
            job_id = bot._start_tagall_job(1, -100777, "Hello {mention}", "", "")
            check("job started (no sync wait)", bool(job_id), job_id)
            job = bot._get_tagall_job(job_id)
            check("job recorded running", job is not None and job.get("status") == "running", job)
            deadline = time.monotonic() + 30
            final = None
            while time.monotonic() < deadline:
                final = bot._get_tagall_job(job_id)
                if final and final.get("status") in ("done", "done_with_errors", "error"):
                    break
                time.sleep(0.2)
            check("job completed in background", final is not None and final.get("status") == "done", final)
            check("all chunks sent", final.get("sent_chunks", 0) == final.get("total_chunks", 0) and final.get("total_chunks", 0) > 1, final)
            check("tagged = all members", final.get("tagged") == 300, final)
        finally:
            try:
                loop.call_soon_threadsafe(loop.stop)
            except Exception:
                pass
            bot.dm, bot.BOT_APP, bot.BOT_LOOP = original_dm, original_app, original_loop
            dm.save = original_save
            if hasattr(bot, "_BOT_IDENTITY_CACHE"):
                bot._BOT_IDENTITY_CACHE.update({"id": None, "username": "", "at": 0.0})


def main():
    test_tagall_background_job_completes()
    print("ALL TAGALL JOB CHECKS PASSED")


if __name__ == "__main__":
    main()
