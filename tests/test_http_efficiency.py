import os
import sys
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


def test_shared_client_singleton():
    c1 = bot._shared_http_client()
    c2 = bot._shared_http_client()
    check("shared client reused (pooling)", c1 is c2)
    check("client not closed", not c1.is_closed)


def test_groups_and_users_caches_exist():
    check("groups response cache present", hasattr(bot.ConfigPageHandler, "_GROUPS_CACHE"))
    check("users scan cache present", hasattr(bot.ConfigPageHandler, "_USERS_SCAN_CACHE"))
    check("groups cache empty initially", bot.ConfigPageHandler._GROUPS_CACHE.get("payload") is None)
    check("users scan cache empty initially", bot.ConfigPageHandler._USERS_SCAN_CACHE.get("memory") == {})


def main():
    test_shared_client_singleton()
    test_groups_and_users_caches_exist()
    print("ALL HTTP EFFICIENCY CHECKS PASSED")


if __name__ == "__main__":
    main()
