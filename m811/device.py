"""Acesso de baixo nível ao mouse via /dev/hidraw (feature reports).

Protocolo descoberto gravando o configurador oficial (ver docs/PROTOCOLO.md):
  - comandos: feature report 0x05 (8 bytes)
  - dados:    feature report 0x08 (até 520 bytes)
"""
import fcntl
import glob
import os
import time

VENDOR = 0x258A
PRODUCTS = (0x002E, 0x002F)  # Aatrox M811 (receptor 2.4G / cabo)
CONFIG_INTERFACE = 1         # a interface 0 é só o mouse; a 1 tem a configuração

REPORT_CMD = 0x05
REPORT_DATA = 0x08
DATA_SIZE = 520

CMD_FIRMWARE = 0x01
CMD_GENERAL = 0x11
CMD_BUTTONS = 0x12
CMD_MACRO = 0x30
CMD_STATUS = 0x90

# Tamanho útil de cada bloco (vai no byte 3 ao gravar)
GENERAL_LEN = 0x92   # 146 -> bloco de 154 bytes com o cabeçalho de 8
BUTTONS_LEN = 0x50   # 80  -> bloco de 88 bytes (20 botões x 4)

# Pausa entre comandos, igual à que o programa oficial usa (~40 ms)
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
    """Lista [(caminho, interface)] de todos os hidraw do mouse."""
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
    """Devolve (caminho, pid) do hidraw da interface de configuração."""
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
    raise DeviceNotFound("Mouse Redragon M811 (258a:002e/002f) não encontrado")


class Mouse:
    def __init__(self, path=None):
        self.fd = None
        if path is None:
            path, self.pid = find_hidraw()
        else:
            self.pid = None
        self.path = path
        try:
            self.fd = os.open(path, os.O_RDWR)
        except PermissionError as e:
            raise PermissionError(
                f"Sem permissão em {path}. Instale a regra udev "
                "(60-redragon-m811.rules) e reconecte o receptor.") from e

    def close(self):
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

    def query(self, cmd):
        """Comando curto que responde no próprio report 0x05."""
        self.command(cmd)
        return self._get(REPORT_CMD, 8)

    def read_block(self, cmd):
        self.command(cmd)
        data = self._get(REPORT_DATA, DATA_SIZE)
        if len(data) < 2 or data[0] != REPORT_DATA or data[1] != cmd:
            raise IOError(f"Resposta inesperada ao ler bloco {cmd:#04x}: {data[:8].hex(' ')}")
        return data

    def write_block(self, cmd, block, length):
        buf = bytearray(DATA_SIZE)
        buf[:len(block)] = block
        buf[0], buf[1], buf[3] = REPORT_DATA, cmd, length
        self._set(buf)
        time.sleep(PAUSE)

    # --- alto nível ----------------------------------------------------------
    def firmware(self):
        r = self.query(CMD_FIRMWARE)
        return bytes(r[2:6]).decode("ascii", "replace").strip("\0")

    def status(self):
        return self.query(CMD_STATUS)

    def read_general(self):
        return self.read_block(CMD_GENERAL)

    def read_buttons(self):
        return self.read_block(CMD_BUTTONS)

    def write_config(self, general, buttons):
        """Grava os dois blocos na mesma ordem que o programa oficial (Apply)."""
        self.write_block(CMD_GENERAL, general, GENERAL_LEN)
        self.write_block(CMD_BUTTONS, buttons, BUTTONS_LEN)
