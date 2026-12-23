"""m811-battery — warns when the wireless mouse battery is low.

Runs in the background (user service, see data/redragon-m811-battery.service):
every few minutes it reads the mouse status and sends a desktop notification when
a warning threshold is crossed. Each warning is sent only once; it is re-armed
when the battery level rises again (charging).

The option is stored in ~/.config/redragon-m811/settings.json ("battery_warning":
true/false), which the app changes from its menu.
"""
import argparse
import os
import sys
import time

from . import i18n
from .device import DeviceNotFound, Mouse
from .i18n import _

LOW, CRITICAL = 20, 10
HYSTERESIS = 5            # the warning is re-armed when the battery goes above threshold + 5
INTERVAL = 300            # seconds between readings
INTERVAL_LOW = 120        # read more often when the battery is low
APP_ID = "io.github.rhayannss.RedragonM811"


def enabled():
    import json
    try:
        with open(i18n.settings_path()) as f:
            return bool(json.load(f).get("battery_warning", True))
    except (OSError, ValueError):
        return True


def set_enabled(on):
    import json
    path = i18n.settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data["battery_warning"] = bool(on)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


SERVICE = "redragon-m811-battery.service"


def _systemctl(*args):
    import subprocess
    try:
        return subprocess.run(["systemctl", "--user", *args, SERVICE], capture_output=True,
                              text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None


def service_enabled():
    """Is the service enabled to start with the session?"""
    r = _systemctl("is-enabled")
    return bool(r and r.stdout.strip() == "enabled")


def set_service(on):
    """Enables (and starts) or disables (and stops) the service. Returns True on success."""
    set_enabled(on)
    if on:
        # "unmask" undoes the block below; "enable --now" enables and starts right away
        _systemctl("unmask")
        r = _systemctl("enable", "--now")
    else:
        # "make install" enables the service for all users (--global), which a user
        # can't undo with "disable"; "mask" blocks it for that user only
        _systemctl("disable", "--now")
        r = _systemctl("mask")
    return bool(r and r.returncode == 0)


def official_app_running():
    """The official software (Wine) also talks to the mouse, and we can't lock against it."""
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    if b"OemDrv.exe" in f.read():
                        return True
            except OSError:
                pass
    return False


def read_battery():
    """(wireless, level), or (None, None) if the mouse is not available."""
    try:
        with Mouse() as m:
            return m.battery()
    except (DeviceNotFound, OSError):
        return None, None


class Notifier:
    """D-Bus notifications (org.freedesktop.Notifications), with no extra dependencies."""

    def __init__(self):
        self.proxy = None
        self.last_id = 0

    def send(self, title, body, critical=False):
        try:
            from gi.repository import Gio, GLib
            if self.proxy is None:
                self.proxy = Gio.DBusProxy.new_for_bus_sync(
                    Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None,
                    "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                    "org.freedesktop.Notifications", None)
            hints = {"urgency": GLib.Variant("y", 2 if critical else 1),
                     "desktop-entry": GLib.Variant("s", APP_ID)}
            res = self.proxy.call_sync(
                "Notify",
                GLib.Variant("(susssasa{sv}i)", ("Redragon Aatrox Pro", self.last_id, APP_ID, title,
                                                body, [], hints, 0 if critical else -1)),
                Gio.DBusCallFlags.NONE, 5000, None)
            self.last_id = res.unpack()[0]
            return True
        except Exception as e:  # noqa: BLE001 — no notification server: try again later
            print(f"m811-battery: notification failed: {e}", file=sys.stderr)
            self.proxy = None
            return False


class Watcher:
    def __init__(self, notifier, low=LOW, critical=CRITICAL):
        self.notifier = notifier
        self.low, self.critical = low, critical
        self.warned = set()   # thresholds already warned about

    def update(self, wireless, level):
        """Processes a reading; returns the threshold just warned about (or None)."""
        if not wireless or level is None:
            # the mouse charges over the cable: re-arm the warnings
            self.warned.clear()
            return None
        for limit in (self.low, self.critical):
            if level > limit + HYSTERESIS:
                self.warned.discard(limit)
        for limit in (self.critical, self.low):
            if level <= limit and limit not in self.warned:
                crit = limit == self.critical
                title = (_("Mouse battery critically low") if crit
                         else _("Mouse battery low"))
                body = _("The Redragon Aatrox Pro battery is at {n}%. Connect the cable to "
                         "charge it.").format(n=level)
                if self.notifier.send(title, body, critical=crit):
                    # a critical warning also counts as the low one
                    self.warned.update(l for l in (self.low, self.critical) if level <= l)
                    return limit
                return None
        return None


def main(argv=None):
    p = argparse.ArgumentParser(prog="m811-battery",
                                description=_("Warns when the mouse battery is low."))
    p.add_argument("--once", action="store_true", help=_("check once and exit"))
    p.add_argument("--test", action="store_true", help=_("send a test notification"))
    i18n.setup()
    args = p.parse_args(argv)
    notifier = Notifier()
    if args.test:
        wireless, level = read_battery()
        shown = level if level is not None else "?"
        ok = notifier.send(_("Mouse battery low"),
                           _("The Redragon Aatrox Pro battery is at {n}%. Connect the cable to "
                             "charge it.").format(n=shown))
        return 0 if ok else 1
    watcher = Watcher(notifier)
    while True:
        level = None
        if enabled() and not official_app_running():
            wireless, level = read_battery()
            watcher.update(wireless, level)
        if args.once:
            return 0
        time.sleep(INTERVAL_LOW if level is not None and level <= LOW + HYSTERESIS
                   else INTERVAL)


if __name__ == "__main__":
    sys.exit(main())
