"""Fastboot-mode (bootloader) info read."""
from .runner import run
from .toolpaths import fastboot_path

# Pretty labels for interesting getvar keys.
_LABELS = {
    "product": "Product",
    "variant": "Variant",
    "serialno": "Serial number",
    "version-bootloader": "Bootloader version",
    "version-baseband": "Baseband version",
    "secure": "Secure",
    "unlocked": "Bootloader unlocked",
    "off-mode-charge": "Off-mode charge",
    "charger-screen-enabled": "Charger screen",
    "battery-voltage": "Battery voltage",
    "battery-soc-ok": "Battery SoC ok",
    "max-download-size": "Max download size",
    "partition-type:userdata": "userdata type",
    "slot-count": "Slot count",
    "current-slot": "Current slot",
}


def _fastboot(args, serial=None, timeout=60):
    cmd = [fastboot_path()]
    if serial:
        cmd += ["-s", serial]
    cmd += args
    return run(cmd, timeout=timeout)


def list_devices():
    rc, out, err = _fastboot(["devices"])
    devices = []
    if rc != 0:
        return devices
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if parts:
            devices.append(parts[0])
    return devices


def read_info(serial=None):
    """`fastboot getvar all` parsed into readable info."""
    devices = list_devices()
    if not devices:
        return ("No fastboot device detected.\nBoot the phone into "
                "bootloader/fastboot mode and connect the cable.")
    if serial is None:
        serial = devices[0]

    # getvar all prints to stderr on most fastboot builds.
    rc, out, err = _fastboot(["getvar", "all"], serial=serial, timeout=60)
    blob = (out + "\n" + err).strip()
    values = {}
    for line in blob.splitlines():
        line = line.strip()
        if line.startswith("(bootloader)"):
            line = line[len("(bootloader)"):].strip()
        if ":" in line:
            k, v = line.split(":", 1)
            values[k.strip()] = v.strip()

    lines = ["=== FASTBOOT MODE - PHONE INFO ===",
             "Serial (fastboot): %s" % serial, ""]
    shown = set()
    for key, label in _LABELS.items():
        if key in values:
            lines.append("%-22s: %s" % (label, values[key]))
            shown.add(key)
    extras = [(k, v) for k, v in values.items() if k not in shown]
    if extras:
        lines.append("")
        lines.append("--- other variables ---")
        for k, v in sorted(extras):
            lines.append("%-22s: %s" % (k, v))
    if len(lines) <= 3:
        lines.append("(no variables returned - device may not support "
                     "getvar all)")
    return "\n".join(lines)
