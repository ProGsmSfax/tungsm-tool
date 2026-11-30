# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Tungsm Tool.
import os
from PyInstaller.utils.hooks import collect_submodules

block_cipher = None

datas = []
# Bundle platform-tools (adb/fastboot) next to the exe if present.
pt = os.path.join(os.getcwd(), "platform-tools")
if os.path.isdir(pt):
    datas.append((pt, "platform-tools"))

hiddenimports = []
try:
    hiddenimports += collect_submodules("comtypes")
except Exception:
    pass

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TungsmTool",
    console=False,
    icon=("assets/tungsm.ico" if os.path.isfile("assets/tungsm.ico") else None),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    name="TungsmTool",
)
