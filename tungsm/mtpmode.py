"""MTP-mode info read.

On Windows the phone in MTP (file-transfer) mode is exposed through the
Windows Portable Devices (WPD) COM API. We read device properties from it.
If the WPD COM path is unavailable we fall back to PnP enumeration via
PowerShell, which at least yields the friendly name / manufacturer.
"""
import os
import json


def read_info():
    if os.name != "nt":
        return ("MTP mode uses the Windows Portable Devices API and is only "
                "available on Windows.\n(Running on a non-Windows host.)")
    info = _read_via_wpd()
    if info:
        return info
    info = _read_via_pnp()
    if info:
        return info
    return ("No MTP device detected.\nSet the phone's USB mode to 'File "
            "transfer / MTP' and connect the cable.")


# ---- WPD COM path -------------------------------------------------------
# Well-known WPD property keys (fmtid GUID, pid).
_WPD_DEVICE = "{26D4979A-E643-4626-9E2B-736DC0C92FDC}"  # WPD_DEVICE_* fmtid
_PROPS = [
    ("Manufacturer", 7),
    ("Model", 8),
    ("Firmware version", 9),
    ("Serial number", 11),
    ("Friendly name", 12),
    ("Device protocol", 14),
    ("Device type", 15),
]


def _read_via_wpd():
    try:
        import comtypes.client as cc  # type: ignore
        from comtypes import GUID  # type: ignore
        from comtypes.automation import VARIANT  # noqa: F401  type: ignore
    except Exception:
        return None
    try:
        import comtypes  # type: ignore
        # PortableDeviceManager CLSID.
        mgr = cc.CreateObject(
            "{0AF10CEC-2ECD-4B92-9581-34F6AE0637F3}",
            interface=None,
        )
    except Exception:
        return None
    try:
        from comtypes.gen import PortableDeviceApiLib as port  # type: ignore
    except Exception:
        try:
            cc.GetModule("portabledeviceapi.dll")
            from comtypes.gen import PortableDeviceApiLib as port  # type: ignore
        except Exception:
            return None
    # Full typed WPD traversal is verbose; the implementation lives in
    # _wpd_impl so this module imports cleanly even without the typelib.
    try:
        from . import _wpd_impl
        return _wpd_impl.read_all()
    except Exception:  # pragma: no cover - depends on host devices
        # Fall through to the PnP enumeration path instead of surfacing a
        # raw error string as if it were device info.
        return None


# ---- PnP fallback -------------------------------------------------------
def _read_via_pnp():
    import subprocess
    ps = (
        "Get-PnpDevice -Class WPD -PresentOnly | "
        "Where-Object {$_.Status -eq 'OK'} | "
        "Select-Object FriendlyName,Manufacturer,InstanceId | "
        "ConvertTo-Json -Compress"
    )
    try:
        p = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        return None
    out = (p.stdout or "").strip()
    if not out:
        return None
    try:
        data = json.loads(out)
    except Exception:
        return None
    if isinstance(data, dict):
        data = [data]
    if not data:
        return None
    lines = ["=== MTP MODE - PHONE INFO ===",
             "(via Windows PnP enumeration)", ""]
    for i, dev in enumerate(data, 1):
        if len(data) > 1:
            lines.append("-- device %d --" % i)
        lines.append("%-16s: %s" % ("Friendly name",
                                    dev.get("FriendlyName", "-")))
        lines.append("%-16s: %s" % ("Manufacturer",
                                    dev.get("Manufacturer", "-")))
        inst = dev.get("InstanceId", "") or ""
        vid = pid = serial = "-"
        for part in inst.split("\\"):
            if "VID_" in part or "PID_" in part:
                for sub in part.split("&"):
                    if sub.startswith("VID_"):
                        vid = sub[4:]
                    elif sub.startswith("PID_"):
                        pid = sub[4:]
            elif part and "VID_" not in part and "PID_" not in part \
                    and part not in ("USB",):
                serial = part
        lines.append("%-16s: %s" % ("USB VID", vid))
        lines.append("%-16s: %s" % ("USB PID", pid))
        lines.append("%-16s: %s" % ("Serial / instance", serial))
        lines.append("")
    return "\n".join(lines).strip()
