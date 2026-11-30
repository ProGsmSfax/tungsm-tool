"""Locate bundled or system adb / fastboot binaries."""
import os
import sys
import shutil


def _app_dir() -> str:
    # When frozen by PyInstaller, binaries live next to the executable.
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _exe(name: str) -> str:
    return name + (".exe" if os.name == "nt" else "")


def _find(name: str) -> str:
    """Return a path to adb/fastboot: bundled copy first, then PATH."""
    exe = _exe(name)
    candidates = []
    # PyInstaller sets _MEIPASS to the bundle dir (the one-folder _internal
    # folder in PyInstaller 6+), where tungsm.spec places platform-tools.
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates += [
            os.path.join(meipass, "platform-tools", exe),
            os.path.join(meipass, exe),
        ]
    app = _app_dir()
    candidates += [
        os.path.join(app, "platform-tools", exe),
        os.path.join(app, "_internal", "platform-tools", exe),
        os.path.join(app, exe),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    found = shutil.which(name)
    if found:
        return found
    # Fall back to the bare name and let the OS resolve (and error) later.
    return name


def adb_path() -> str:
    return _find("adb")


def fastboot_path() -> str:
    return _find("fastboot")
