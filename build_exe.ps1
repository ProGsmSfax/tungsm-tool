# Build Tungsm Tool.exe on Windows with PyInstaller.
# Usage (PowerShell):  .\build_exe.ps1
$ErrorActionPreference = "Stop"

python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt

# Fetch Android platform-tools (adb/fastboot) to bundle, if not already present.
if (-not (Test-Path ".\platform-tools\adb.exe")) {
    Write-Host "Downloading Android platform-tools..."
    $url = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
    Invoke-WebRequest -Uri $url -OutFile "platform-tools.zip"
    Expand-Archive -Path "platform-tools.zip" -DestinationPath "." -Force
    Remove-Item "platform-tools.zip"
}

pyinstaller --noconfirm --clean tungsm.spec

Write-Host "Done. Output: dist\TungsmTool\TungsmTool.exe"
