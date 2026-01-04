import platform
import subprocess
import re
from typing import Optional

def safe_run(cmd: list[str], timeout: int = 3) -> Optional[str]:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=timeout).decode(errors="ignore")
        return out
    except Exception:
        return None

def get_default_gateway() -> Optional[str]:
    """Best-effort default gateway detection (no external deps)."""
    system = platform.system().lower()

    if "windows" in system:
        out = safe_run(["ipconfig"])
        if not out:
            return None
        # Match: Default Gateway . . . . . . . . . : 192.168.1.1
        m = re.search(r"Default Gateway[\s\.]*:\s*([0-9\.]+)", out)
        return m.group(1) if m else None

    if "linux" in system:
        out = safe_run(["ip", "route"])
        if not out:
            return None
        # Match: default via 192.168.1.1 dev wlan0 ...
        m = re.search(r"default\s+via\s+([0-9\.]+)", out)
        return m.group(1) if m else None

    if "darwin" in system:
        out = safe_run(["route", "-n", "get", "default"])
        if not out:
            return None
        m = re.search(r"gateway:\s*([0-9\.]+)", out)
        return m.group(1) if m else None

    return None
