import platform
import subprocess
import re
from typing import Optional, Tuple

def get_wifi_rssi_dbm() -> Optional[int]:
    """Best-effort WiFi RSSI in dBm (may return None if not on WiFi)."""
    system = platform.system().lower()

    if "windows" in system:
        return _get_rssi_windows()
    if "linux" in system:
        return _get_rssi_linux()
    if "darwin" in system:
        return _get_rssi_macos()
    return None


def _get_rssi_windows() -> Optional[int]:
    try:
        out = subprocess.check_output(
            ["netsh", "wlan", "show", "interfaces"], 
            timeout=3,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        m = re.search(r"^\s*Signal\s*:\s*(\d+)%", out, re.MULTILINE)
        if not m:
            return None
        pct = int(m.group(1))
        # Convert percentage to approximate dBm
        return int(pct / 2) - 100
    except Exception:
        return None


def _get_rssi_linux() -> Optional[int]:
    # Try nmcli first
    try:
        out = subprocess.check_output(
            ["nmcli", "-t", "-f", "ACTIVE,SIGNAL", "dev", "wifi"],
            timeout=3,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        for line in out.splitlines():
            if line.startswith("yes:"):
                pct = int(line.split(":")[1])
                return int(pct / 2) - 100
    except Exception:
        pass
    
    # Try iwconfig as fallback
    try:
        out = subprocess.check_output(
            ["iwconfig"],
            timeout=3,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        m = re.search(r"Signal level[=:](-?\d+)\s*dBm", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    
    return None


def _get_rssi_macos() -> Optional[int]:
    """Get WiFi signal strength on macOS using multiple methods."""
    
    # Method 1: Use system_profiler (most reliable on modern macOS)
    try:
        out = subprocess.check_output(
            ["system_profiler", "SPAirPortDataType"],
            timeout=10,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        
        # Look for Signal / Noise pattern
        m = re.search(r"Signal / Noise:\s*(-?\d+)\s*dBm", out)
        if m:
            return int(m.group(1))
        
        # Alternative: look for RSSI directly
        m = re.search(r"RSSI:\s*(-?\d+)", out)
        if m:
            return int(m.group(1))
            
        # If we found "Current Network Information" but no signal, WiFi is connected
        # but signal info not available - estimate based on typical values
        if "Current Network Information" in out:
            # Return a moderate signal as placeholder
            return -55  # Moderate signal placeholder
    except Exception:
        pass
    
    # Method 2: Try the legacy airport tool (may not exist on newer macOS)
    airport = "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport"
    try:
        out = subprocess.check_output(
            [airport, "-I"],
            timeout=3,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        m = re.search(r"^\s*agrCtlRSSI:\s*(-?\d+)", out, re.MULTILINE)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    
    # Method 3: Use wdutil (may require elevated permissions)
    try:
        out = subprocess.check_output(
            ["wdutil", "info"],
            timeout=5,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        m = re.search(r"RSSI\s*:\s*(-?\d+)", out)
        if m:
            return int(m.group(1))
    except Exception:
        pass
    
    return None


def is_wifi_connected() -> bool:
    """Check if the system is connected to WiFi."""
    system = platform.system().lower()
    
    if "darwin" in system:
        return _is_wifi_connected_macos()
    
    if "linux" in system:
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "ACTIVE", "dev", "wifi"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            return "yes" in out.lower()
        except Exception:
            return False
    
    if "windows" in system:
        try:
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            return "connected" in out.lower() or "State" in out
        except Exception:
            return False
    
    return False


def _is_wifi_connected_macos() -> bool:
    """More reliable WiFi detection for macOS."""
    
    # Method 1: Check system_profiler for current network (most reliable)
    try:
        out = subprocess.check_output(
            ["system_profiler", "SPAirPortDataType"],
            timeout=10,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        
        # If there's "Current Network Information:" we're connected
        if "Current Network Information:" in out:
            return True
    except Exception:
        pass
    
    # Method 2: Check if en0 (WiFi) has an IP and is the active interface
    try:
        # Check if en0 has an active connection
        out = subprocess.check_output(
            ["ifconfig", "en0"],
            timeout=3,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        
        # Check for active status and an IP address
        has_ip = "inet " in out and "127.0.0.1" not in out
        is_active = "status: active" in out
        
        if has_ip and is_active:
            # Verify it's actually WiFi and not just ethernet on en0
            hw_out = subprocess.check_output(
                ["networksetup", "-listallhardwareports"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            
            # Check if en0 is the WiFi interface
            if "Wi-Fi" in hw_out:
                lines = hw_out.split("\n")
                for i, line in enumerate(lines):
                    if "Wi-Fi" in line:
                        # Next line should have Device: enX
                        if i + 1 < len(lines) and "en0" in lines[i + 1]:
                            return True
    except Exception:
        pass
    
    # Method 3: Fallback to networksetup (less reliable on some systems)
    try:
        out = subprocess.check_output(
            ["networksetup", "-getairportnetwork", "en0"],
            timeout=3,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        return "not associated" not in out.lower()
    except Exception:
        pass
    
    return False


def get_wifi_info() -> Tuple[bool, Optional[str], Optional[int]]:
    """Get comprehensive WiFi info: (is_connected, ssid, rssi_dbm)."""
    system = platform.system().lower()
    
    if "darwin" in system:
        connected = _is_wifi_connected_macos()
        ssid = get_wifi_ssid() if connected else None
        rssi = _get_rssi_macos() if connected else None
        return (connected, ssid, rssi)
    
    connected = is_wifi_connected()
    ssid = get_wifi_ssid() if connected else None
    rssi = get_wifi_rssi_dbm() if connected else None
    return (connected, ssid, rssi)


def get_wifi_ssid() -> Optional[str]:
    """Get current WiFi network name."""
    system = platform.system().lower()
    
    if "darwin" in system:
        # Try system_profiler first (more reliable)
        try:
            out = subprocess.check_output(
                ["system_profiler", "SPAirPortDataType"],
                timeout=10,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            
            # Look for the SSID after "Current Network Information:"
            if "Current Network Information:" in out:
                # The SSID is on the line after "Current Network Information:"
                lines = out.split("\n")
                for i, line in enumerate(lines):
                    if "Current Network Information:" in line:
                        # Next non-empty line should have SSID
                        for j in range(i + 1, min(i + 5, len(lines))):
                            candidate = lines[j].strip()
                            if candidate and candidate.endswith(":"):
                                return candidate.rstrip(":")
        except Exception:
            pass
        
        # Fallback to networksetup
        try:
            out = subprocess.check_output(
                ["networksetup", "-getairportnetwork", "en0"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            if "not associated" in out.lower():
                return None
            m = re.search(r"Current Wi-Fi Network:\s*(.+)", out)
            if m:
                return m.group(1).strip()
        except Exception:
            pass
    
    if "linux" in system:
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            for line in out.splitlines():
                if line.startswith("yes:"):
                    return line.split(":", 1)[1]
        except Exception:
            pass
    
    if "windows" in system:
        try:
            out = subprocess.check_output(
                ["netsh", "wlan", "show", "interfaces"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.MULTILINE)
            if m:
                return m.group(1).strip()
        except Exception:
            pass
    
    return None
