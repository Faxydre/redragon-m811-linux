"""Low-level access to the mouse through /dev/hidraw (feature reports).

Protocol found by recording the official configurator (see docs/PROTOCOL.md):
  - commands: feature report 0x05 (8 bytes)
  - data:     feature report 0x08 (up to 520 bytes)
"""
import fcntl
import glob
import os
import contextlib
import time

from .config import with_profile_of
from .i18n import _

VENDOR = 0x258A
PID_WIRED, PID_WIRELESS = 0x002E, 0x002F   # M811 on the cable / through the 2.4G receiver
PRODUCTS = (PID_WIRED, PID_WIRELESS)
CONFIG_INTERFACE = 1         # interface 0 is just the mouse; 1 has the configuration

REPORT_CMD = 0x05
REPORT_DATA = 0x08
DATA_SIZE = 520

CMD_FIRMWARE = 0x01
CMD_GENERAL = 0x11
CMD_BUTTONS = 0x12
CMD_MACRO = 0x30
CMD_STATUS = 0x90
# Through the wireless receiver the blocks use other commands (captured from the official software):
WIRELESS_CMD = {CMD_GENERAL: 0x21, CMD_BUTTONS: 0x22}

# Useful size of each block (goes in byte 3 when writing)
GENERAL_LEN = 0x92   # 146 -> 154-byte block including the 8-byte header
BUTTONS_LEN = 0x50   # 80  -> 88-byte block (20 buttons x 4)

# Pause between commands, same as the official software (~40 ms)
PAUSE = 0.045


def _ioc(direction, nr, size):
    return (direction << 30) | (size << 16) | (ord("H") << 8) | nr


def HIDIOCSFEATURE(size):
    return _ioc(3, 0x06, size)


def HIDIOCGFEATURE(size):
    return _ioc(3, 0x07, size)


class DeviceNotFound(Exception):
    pass


def list_hidraw():
    """Lists [(path, interface)] for all of the mouse's hidraw devices."""
    found = []
    for path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(os.path.join(path, "device", "uevent")) as f:
                uevent = f.read()
        except OSError:
            continue
        hid_id = next((l.split("=", 1)[1] for l in uevent.splitlines()
                       if l.startswith("HID_ID=")), "")
        try:
            _, vid, pid = (int(x, 16) for x in hid_id.split(":"))
        except ValueError:
            continue
        if vid == VENDOR and pid in PRODUCTS:
            iface = os.path.realpath(os.path.join(path, "device", "..")).rsplit(".", 1)[-1]
            found.append(("/dev/" + os.path.basename(path), int(iface) if iface.isdigit() else -1))
    return found


def find_hidraw():
    """Returns (path, pid) of the configuration interface's hidraw device."""
    for path in sorted(glob.glob("/sys/class/hidraw/hidraw*")):
        try:
            with open(os.path.join(path, "device", "uevent")) as f:
                uevent = f.read()
        except OSError:
            continue
        hid_id = next((l.split("=", 1)[1] for l in uevent.splitlines()
                       if l.startswith("HID_ID=")), "")
        try:
            _, vid, pid = (int(x, 16) for x in hid_id.split(":"))
        except ValueError:
            continue
        if vid != VENDOR or pid not in PRODUCTS:
            continue
        iface = os.path.realpath(os.path.join(path, "device", ".."))
        if iface.rsplit(".", 1)[-1] == str(CONFIG_INTERFACE):
            return "/dev/" + os.path.basename(path), pid
    raise DeviceNotFound(_("Redragon Aatrox Pro mouse (258a:002e/002f) not found. "
                           "Is the receiver or cable connected?"))


def _lock_path():
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return os.path.join(base, f"redragon-m811-{os.getuid()}.lock")


def exclusive(method):
    """One command sequence at a time across this project's programs (app, command line
    and battery service): a command in the middle of another read corrupts the reply."""
    def wrapper(self, *args, **kwargs):
        with self.locked():
            return method(self, *args, **kwargs)
    wrapper.__name__ = method.__name__
    wrapper.__doc__ = method.__doc__
    return wrapper


class Mouse:
    def __init__(self, path=None):
        self.fd = None
        self._lock_fd = None
        self._lock_depth = 0
        if path is None:
            path, self.pid = find_hidraw()
        else:
            self.pid = None
        self.path = path
        try:
            self.fd = os.open(path, os.O_RDWR)
        except PermissionError as e:
            raise PermissionError(
                _("No permission to access {path}. Install the udev rule "
                  "(60-redragon-m811.rules) and reconnect the receiver.").format(path=path)) from e

    @contextlib.contextmanager
    def locked(self):
        if self._lock_depth == 0:
            if self._lock_fd is None:
                self._lock_fd = os.open(_lock_path(), os.O_RDWR | os.O_CREAT, 0o600)
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX)
        self._lock_depth += 1
        try:
            yield
        finally:
            self._lock_depth -= 1
            if self._lock_depth == 0:
                fcntl.flock(self._lock_fd, fcntl.LOCK_UN)

    def close(self):
        if self._lock_fd is not None:
            os.close(self._lock_fd)
            self._lock_fd = None
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # --- feature reports ---------------------------------------------------
    def _set(self, data):
        buf = bytearray(data)
        fcntl.ioctl(self.fd, HIDIOCSFEATURE(len(buf)), buf)

    def _get(self, report_id, size):
        buf = bytearray(size)
        buf[0] = report_id
        n = fcntl.ioctl(self.fd, HIDIOCGFEATURE(size), buf)
        return bytes(buf[:n])

    def command(self, cmd):
        self._set(bytes([REPORT_CMD, cmd, 0, 0, 0, 0, 0, 0]))
        time.sleep(PAUSE)

    @exclusive
    def query(self, cmd):
        """Short command answered in report 0x05 itself."""
        self.command(cmd)
        return self._get(REPORT_CMD, 8)

    @exclusive
    def read_block(self, cmd):
        self.command(cmd)
        data = self._get(REPORT_DATA, DATA_SIZE)
        if len(data) < 2 or data[0] != REPORT_DATA or data[1] != cmd:
            raise IOError(f"Unexpected reply while reading block {cmd:#04x}: {data[:8].hex(' ')}")
        return data

    @exclusive
    def write_block(self, cmd, block, length):
        buf = bytearray(DATA_SIZE)
        buf[:len(block)] = block
        buf[0], buf[1], buf[3] = REPORT_DATA, cmd, length
        self._set(buf)
        time.sleep(PAUSE)

    # --- high level ----------------------------------------------------------
    def firmware(self):
        r = self.query(CMD_FIRMWARE)
        return bytes(r[2:6]).decode("ascii", "replace").strip("\0")

    def status(self):
        return self.query(CMD_STATUS)

    @property
    def wireless(self):
        return self.pid == PID_WIRELESS

    def battery(self):
        """(wireless, level in %) from status 0x90.

        Observed: `05 90 10 02` on the cable, `05 90 11 63` wireless (0x63 = 99%).
        On the cable the level is not sent (the mouse is charging): returns None."""
        st = self.status()
        if len(st) < 4 or st[1] != CMD_STATUS:
            return None, None
        wireless = bool(st[2] & 0x01)
        level = st[3] if wireless and st[3] <= 100 else None
        return wireless, level

    def _block_cmd(self, cmd):
        return WIRELESS_CMD.get(cmd, cmd) if self.wireless else cmd

    def _read_config_block(self, cmd):
        """Reads a block; wireless uses command 0x2x and returns the block with the cable
        header (08 11 / 08 12), so profiles and copies are the same in both modes."""
        data = bytearray(self.read_block(self._block_cmd(cmd)))
        data[1] = cmd
        return bytes(data)

    def read_general(self):
        return self._read_config_block(CMD_GENERAL)

    def read_buttons(self):
        return self._read_config_block(CMD_BUTTONS)

    @exclusive
    def write_macro(self, report):
        """Writes a macro (full 520-byte packet built by macro.Macro.report)."""
        if len(report) != DATA_SIZE or report[:3] != bytes([REPORT_DATA, CMD_MACRO, 0x02]):
            raise ValueError("invalid macro packet")
        self._set(report)
        time.sleep(PAUSE)

    def read_buttons_safe(self):
        """Button block, or None if it can't be read.

        (Before commands 0x21/0x22 were found, wireless reads failed with EPIPE; if that
        happens again, the caller uses the copy kept by profile.py.)"""
        try:
            return self.read_buttons()
        except OSError:
            if not self.wireless:
                raise
            return None

    @exclusive
    def write_config(self, general, buttons, macros=None):
        """Writes everything in the same order as the official software (Apply):
        general block, macros and finally the button block that points to them.
        macros: {index: macro.Macro}. buttons=None writes only the general block.
        The active profile keeps its own marker."""
        general = with_profile_of(general, self.read_general())
        self.write_block(self._block_cmd(CMD_GENERAL), general, GENERAL_LEN)
        if buttons is None:
            return
        for index, macro in sorted((macros or {}).items()):
            self.write_macro(macro.report(index))
        self.write_block(self._block_cmd(CMD_BUTTONS), buttons, BUTTONS_LEN)
