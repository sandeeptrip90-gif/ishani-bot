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


def main():
    test_shared_client_singleton()
    print("ALL HTTP EFFICIENCY CHECKS PASSED")


if __name__ == "__main__":
    main()
