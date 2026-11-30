"""Typed WPD traversal (Windows only), isolated so mtpmode imports cleanly.

Uses comtypes to talk to the Windows Portable Devices API and read the
WPD_DEVICE_* properties of every connected MTP device.
"""
import comtypes.client as cc
from comtypes import GUID
from comtypes.automation import VARIANT

# WPD_DEVICE_OBJECT_ID is always "DEVICE".
_DEVICE_OBJECT_ID = "DEVICE"

# WPD_DEVICE_* property key fmtid and the pids we care about.
_FMTID_DEVICE = GUID("{26D4979A-E643-4626-9E2B-736DC0C92FDC}")
_DEVICE_PROPS = [
    ("Manufacturer", 7),
    ("Model", 8),
    ("Firmware version", 9),
    ("Power level", 10),
    ("Serial number", 11),
    ("Friendly name", 12),
    ("Protocol", 14),
    ("Type", 15),
]


def _load():
    cc.GetModule("portabledeviceapi.dll")
    cc.GetModule("portabledevicetypes.dll")
    from comtypes.gen import PortableDeviceApiLib as api
    from comtypes.gen import PortableDeviceTypesLib as types
    return api, types


def read_all():
    api, types = _load()

    manager = cc.CreateObject(
        api.PortableDeviceManager, clsctx=1, interface=api.IPortableDeviceManager
    )

    # IPortableDeviceManager::GetDevices takes an [in,out] DWORD* count and an
    # [in,out] LPWSTR* array. Pass real ctypes pointers, not Python lists.
    import ctypes
    count = ctypes.c_ulong(0)
    manager.GetDevices(ctypes.POINTER(ctypes.c_wchar_p)(), ctypes.byref(count))
    n = count.value
    if not n:
        return None

    ids = (ctypes.c_wchar_p * n)()
    manager.GetDevices(ctypes.cast(ids, ctypes.POINTER(ctypes.c_wchar_p)),
                       ctypes.byref(count))

    n = count.value
    out_lines = ["=== MTP MODE - PHONE INFO ===",
                 "(via Windows Portable Devices)", ""]
    for idx in range(n):
        dev_id = ids[idx]
        if n > 1:
            out_lines.append("-- device %d --" % (idx + 1))
        out_lines += _read_one(api, types, dev_id)
        out_lines.append("")
    return "\n".join(out_lines).strip()


def _read_one(api, types, dev_id):
    lines = []
    device = cc.CreateObject(
        api.PortableDevice, clsctx=1, interface=api.IPortableDevice
    )
    values = cc.CreateObject(
        types.PortableDeviceValues, clsctx=1,
        interface=api.IPortableDeviceValues,
    )
    device.Open(dev_id, values)

    props = device.Content().Properties()

    keys = cc.CreateObject(
        types.PortableDeviceKeyCollection, clsctx=1,
        interface=api.IPortableDeviceKeyCollection,
    )
    from comtypes.gen import PortableDeviceApiLib as _api
    key_objs = []
    for _label, pid in _DEVICE_PROPS:
        k = _api._tagpropertykey()
        k.fmtid = _FMTID_DEVICE
        k.pid = pid
        keys.Add(k)
        key_objs.append(k)

    result = props.GetValues(_DEVICE_OBJECT_ID, keys)
    for (label, pid), k in zip(_DEVICE_PROPS, key_objs):
        try:
            val = result.GetStringValue(k)
        except Exception:
            try:
                val = str(result.GetUnsignedIntegerValue(k))
            except Exception:
                val = "-"
        lines.append("%-18s: %s" % (label, val))
    return lines
