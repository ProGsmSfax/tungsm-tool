"""ADB-mode operations: device info and FRP erase."""
from .runner import run
from .toolpaths import adb_path

# getprop keys shown as "phone info" in ADB mode.
_PROPS = [
    ("Manufacturer", "ro.product.manufacturer"),
    ("Brand", "ro.product.brand"),
    ("Model", "ro.product.model"),
    ("Device", "ro.product.device"),
    ("Android version", "ro.build.version.release"),
    ("SDK / API level", "ro.build.version.sdk"),
    ("Security patch", "ro.build.version.security_patch"),
    ("Build ID", "ro.build.display.id"),
    ("Build fingerprint", "ro.build.fingerprint"),
    ("Baseband", "gsm.version.baseband"),
    ("Bootloader", "ro.bootloader"),
    ("Hardware", "ro.hardware"),
    ("CPU ABI", "ro.product.cpu.abi"),
    ("Serial (prop)", "ro.serialno"),
]


def _adb(args, serial=None, timeout=60):
    cmd = [adb_path()]
    if serial:
        cmd += ["-s", serial]
    cmd += args
    return run(cmd, timeout=timeout)


def list_devices():
    """Return a list of (serial, state) for attached devices."""
    rc, out, err = _adb(["devices"])
    devices = []
    if rc != 0:
        return devices
    for line in out.splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split("\t")
        if len(parts) == 2:
            devices.append((parts[0].strip(), parts[1].strip()))
    return devices


def read_info(serial=None):
    """Return a formatted multi-line string of device info, or an error line."""
    devices = list_devices()
    if not devices:
        return "No ADB device detected.\nEnsure USB debugging is ON and the cable is connected."

    unauthorized = [s for s, st in devices if st == "unauthorized"]
    if unauthorized and not any(st == "device" for _, st in devices):
        return ("Device is UNAUTHORIZED.\nAccept the 'Allow USB debugging' prompt "
                "on the phone, then read again.")

    if serial is None:
        for s, st in devices:
            if st == "device":
                serial = s
                break
    if serial is None:
        return "No authorized ADB device (states: %s)." % \
            ", ".join("%s=%s" % (s, st) for s, st in devices)

    lines = ["=== ADB MODE - PHONE INFO ===", "Serial (adb): %s" % serial, ""]
    # Pull all props once, then look up — far faster than 1 call per key.
    rc, out, err = _adb(["-s", serial, "shell", "getprop"], serial=None)
    props = {}
    if rc == 0:
        for ln in out.splitlines():
            ln = ln.strip()
            if ln.startswith("[") and "]: [" in ln:
                k, v = ln.split("]: [", 1)
                props[k[1:]] = v.rstrip("]")
    for label, key in _PROPS:
        lines.append("%-20s: %s" % (label, props.get(key, "-")))

    # IMEI (may be blocked on Android 10+ without privileges).
    rc, out, err = _adb(["-s", serial, "shell",
                         "service call iphonesubinfo 1"])
    if rc == 0 and out:
        imei = _decode_service_call(out)
        if imei:
            lines.append("%-20s: %s" % ("IMEI", imei))

    return "\n".join(lines)


def _decode_service_call(out):
    """Decode the parcel returned by `service call iphonesubinfo 1`.

    Each parcel line ends with its ASCII rendering in single quotes, where
    every digit is followed by the high byte of its UTF-16 code unit ('.').
    Read only those quoted segments (odd split indices) and keep digits.
    """
    parts = out.split("'")
    text = "".join(parts[1::2])
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) < 14:
        return None
    return digits[:15]


# Ordered set of FRP-removal actions that work while USB debugging is
# authorized. They mark setup as complete and clear the stored Google
# account / setup-wizard state so the device can be set up again.
_FRP_STEPS = [
    (["shell", "settings", "put", "secure", "user_setup_complete", "1"],
     "mark user setup complete"),
    (["shell", "settings", "put", "global", "device_provisioned", "1"],
     "mark device provisioned"),
    (["shell", "content", "insert", "--uri", "content://settings/secure",
      "--bind", "name:s:user_setup_complete", "--bind", "value:s:1"],
     "insert user_setup_complete"),
    (["shell", "content", "insert", "--uri", "content://settings/global",
      "--bind", "name:s:device_provisioned", "--bind", "value:i:1"],
     "insert device_provisioned"),
    (["shell", "pm", "clear", "com.google.android.gsf.login"],
     "clear Google login (gsf)"),
    (["shell", "pm", "clear", "com.google.android.gsf"],
     "clear Google services framework"),
    (["shell", "pm", "clear", "com.google.android.gms"],
     "clear Google Play services"),
    (["shell", "am", "start", "-n",
      "com.google.android.gsf.login/.LoginActivity"],
     "open account login (optional)"),
]


def erase_frp(serial=None, log=None):
    """Run the ADB FRP-removal sequence. `log` is an optional callback(str)."""
    def _emit(msg):
        if log:
            log(msg)

    devices = list_devices()
    authorized = [s for s, st in devices if st == "device"]
    if not authorized:
        _emit("No authorized ADB device. Enable USB debugging and accept the "
              "prompt on the phone.")
        return False
    if serial is None:
        serial = authorized[0]

    _emit("Target device: %s" % serial)
    _emit("Starting FRP erase (ADB mode)...")
    ok_any = False
    for args, desc in _FRP_STEPS:
        rc, out, err = _adb(args, serial=serial, timeout=45)
        status = "OK" if rc == 0 else "skip (rc=%s)" % rc
        if rc == 0:
            ok_any = True
        detail = out or err
        _emit("  [%s] %s%s" % (status, desc,
                               (" - " + detail) if detail else ""))
    _emit("FRP sequence finished. Reboot the phone and re-run setup.")
    _emit("If the account page still appears, remove the Google account "
          "from the opened login screen, then reboot.")
    return ok_any


def reboot(serial=None, target=None):
    args = ["reboot"] + ([target] if target else [])
    return _adb(args, serial=serial)
