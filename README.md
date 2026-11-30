# Tungsm Tool

A Windows desktop utility for phone servicing. It reads device information in
three connection modes and can clear Factory Reset Protection (FRP) state over
ADB.

## Features

| Mode | Action | Notes |
|------|--------|-------|
| **MTP** | Read phone info | Windows Portable Devices (WPD) API; falls back to PnP enumeration |
| **ADB** | Read phone info | Manufacturer, model, Android version, build, baseband, IMEI, ... |
| **Fastboot** | Read phone info | Parses `fastboot getvar all` (bootloader, unlock state, slots, ...) |
| **ADB** | Erase FRP | Clears Factory Reset Protection / setup-wizard state via ADB |

## Requirements to use the built exe

- Windows 10/11
- Correct USB driver for the phone installed
- **ADB mode / FRP:** USB debugging enabled and authorized on the phone
- **Fastboot mode:** phone booted into bootloader/fastboot
- **MTP mode:** phone USB mode set to "File transfer / MTP"

`adb.exe` / `fastboot.exe` are bundled next to the exe in `platform-tools\`.

## FRP erase - how it works

With USB debugging authorized, the tool marks setup as complete and clears the
stored Google account / setup-wizard state:

- `settings put secure user_setup_complete 1`
- `settings put global device_provisioned 1`
- `content insert` equivalents of the above
- `pm clear` of `com.google.android.gsf.login`, `...gsf`, `...gms`
- opens the account login screen so a leftover account can be removed

Then reboot the phone and run setup again. Effectiveness varies by brand and
Android version; this is a standard repair-shop approach, not an exploit.

> Use only on devices you own or are authorized to service.

## Run from source (any OS, MTP is Windows-only)

```bash
python main.py
```

Needs Python 3.8+ (Tkinter ships with CPython). `adb`/`fastboot` are taken from
a local `platform-tools/` folder if present, otherwise from PATH.

## Build the Windows exe

On a Windows machine with Python installed:

```powershell
.\build_exe.ps1
```

Output: `dist\TungsmTool\TungsmTool.exe` (with `platform-tools\` bundled
alongside). The script downloads platform-tools automatically.
