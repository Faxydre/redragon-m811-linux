"""Perfis (.json) e backup automático da configuração do mouse."""
import json
import os
import time

FORMAT = "redragon-m811-linux"
VERSION = 1


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    path = os.path.join(base, "redragon-m811")
    os.makedirs(path, exist_ok=True)
    return path


def save(path, general, buttons, firmware=""):
    data = {
        "format": FORMAT,
        "version": VERSION,
        "firmware": firmware,
        "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
        "general": bytes(general[:154]).hex(),
        "buttons": bytes(buttons[:88]).hex(),
    }
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def load(path):
    with open(path) as f:
        data = json.load(f)
    if data.get("format") != FORMAT:
        raise ValueError("Arquivo não é um perfil do redragon-m811-linux")
    general = bytes.fromhex(data["general"])
    buttons = bytes.fromhex(data["buttons"])
    if len(general) != 154 or len(buttons) != 88 or general[:2] != b"\x08\x11" \
            or buttons[:2] != b"\x08\x12":
        raise ValueError("Perfil corrompido")
    return general, buttons


def original_backup_path():
    return os.path.join(state_dir(), "original.json")


def ensure_original_backup(general, buttons, firmware=""):
    """Na primeira vez que o programa lê o mouse, guarda a configuração de fábrica/atual."""
    path = original_backup_path()
    if not os.path.exists(path):
        save(path, general, buttons, firmware)
    return path
