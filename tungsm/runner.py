"""Thin subprocess helper used by every backend."""
import subprocess
import os


def run(cmd, timeout=60):
    """Run a command list and return (rc, stdout, stderr).

    Never raises on a non-zero exit; callers inspect rc.
    """
    creationflags = 0
    if os.name == "nt":
        # Hide the console window when launched from a frozen GUI exe.
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=creationflags,
        )
        return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
    except FileNotFoundError:
        return 127, "", "binary not found: %s" % cmd[0]
    except subprocess.TimeoutExpired:
        return 124, "", "timed out after %ss" % timeout
