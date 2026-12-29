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


def main():
    dm = bot.dm
    gid = -1002350372764
    # Ensure a record exists.
    dm.observe_group(gid, "06. Spurs daily 5% earning plan", persist=True)

    # Business keys used by the Group Welcome card (Save button).
    for key, value in [
        ("welcome_message", "2027 SE PHELE DAILY 5% EARNING PLAN AA GAYA HAI!"),
        ("welcome_button_label", "Ishani se baat kro"),
    ]:
        ok = dm.set_group_details(bot.ADMIN_ID, bot.ADMIN_ID, gid, key, value)
        check(f"set_group_details({key}) allowed", ok is True, key)
    check("welcome_message stored", dm.get_group_business(gid).get("welcome_message", "").startswith("2027"))
    check("welcome_button_label stored", dm.get_group_business(gid).get("welcome_button_label") == "Ishani se baat kro")

    # Settings key used by the Enabled toggle (autosave).
    ok_off = dm.set_group_details(bot.ADMIN_ID, bot.ADMIN_ID, gid, "welcome_enabled", "false")
    check("welcome_enabled=false allowed", ok_off is True)
    check("welcome_enabled stored false", dm.get_group_settings(gid).get("welcome_enabled") is False)
    ok_on = dm.set_group_details(bot.ADMIN_ID, bot.ADMIN_ID, gid, "welcome_enabled", "true")
    check("welcome_enabled=true allowed", ok_on is True)
    check("welcome_enabled stored true", dm.get_group_settings(gid).get("welcome_enabled") is True)

    # Unknown keys must still be rejected.
    check("unknown key rejected", dm.set_group_details(bot.ADMIN_ID, bot.ADMIN_ID, gid, "evil_key", "x") is False)
    print("ALL SETTINGS ALLOWLIST CHECKS PASSED")


if __name__ == "__main__":
    main()
