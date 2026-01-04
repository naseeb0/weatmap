import platform
import subprocess
import re
from typing import Optional

def ping_once(host: str, timeout_ms: int = 800) -> Optional[float]:
    """Returns RTT in ms if ping succeeds, else None."""
    system = platform.system().lower()
    if "windows" in system:
        cmd = ["ping", "-n", "1", "-w", str(timeout_ms), host]
        proc_timeout = 2
    else:
        cmd = ["ping", "-c", "1", host]
        proc_timeout = 2

    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=proc_timeout).decode(errors="ignore")
    except Exception:
        return None

    m = re.search(r"time[=<]\s*([\d\.]+)\s*ms", out)
    if m:
        return float(m.group(1))
    return None
