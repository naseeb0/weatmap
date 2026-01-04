import platform
import subprocess
import re
from typing import List, Optional
from app.models import CongestionEntry


def scan_congestion() -> List[CongestionEntry]:
    """Scan nearby WiFi networks."""
    system = platform.system().lower()

    if "windows" in system:
        return _scan_windows()
    if "linux" in system:
        return _scan_linux()
    if "darwin" in system:
        return _scan_macos()
    return []


def _scan_windows() -> List[CongestionEntry]:
    try:
        out = subprocess.check_output(
            ["netsh", "wlan", "show", "networks", "mode=bssid"],
            timeout=10,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
    except Exception:
        return []
    
    entries: List[CongestionEntry] = []
    current_ssid = ""
    bssid = ""
    signal_dbm: Optional[int] = None
    channel: Optional[int] = None

    for line in out.splitlines():
        line = line.strip()
        m = re.match(r"^SSID\s+\d+\s*:\s*(.*)$", line)
        if m:
            current_ssid = m.group(1).strip()
            continue
        m = re.match(r"^BSSID\s+\d+\s*:\s*([0-9A-Fa-f:]+)$", line)
        if m:
            bssid = m.group(1)
            signal_dbm = None
            channel = None
            continue
        m = re.match(r"^Signal\s*:\s*(\d+)%$", line)
        if m:
            pct = int(m.group(1))
            signal_dbm = int(pct / 2) - 100
            continue
        m = re.match(r"^Channel\s*:\s*(\d+)$", line)
        if m:
            channel = int(m.group(1))
            if bssid:
                entries.append(CongestionEntry(
                    ssid=current_ssid, 
                    bssid=bssid, 
                    channel=channel, 
                    signal_dbm=signal_dbm
                ))
            continue
    return entries


def _scan_linux() -> List[CongestionEntry]:
    try:
        out = subprocess.check_output(
            ["nmcli", "-t", "-f", "SSID,BSSID,CHAN,SIGNAL", "dev", "wifi", "list"],
            timeout=10,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
    except Exception:
        return []
    
    entries: List[CongestionEntry] = []
    for line in out.splitlines():
        parts = line.split(":")
        if len(parts) < 4:
            continue
        ssid, bssid, chan, sig = parts[0], parts[1], parts[2], parts[3]
        try:
            channel = int(chan) if chan else None
        except Exception:
            channel = None
        try:
            pct = int(sig) if sig else 0
            signal_dbm = int(pct / 2) - 100
        except Exception:
            signal_dbm = None
        entries.append(CongestionEntry(
            ssid=ssid, 
            bssid=bssid, 
            channel=channel, 
            signal_dbm=signal_dbm
        ))
    return entries


def _scan_macos() -> List[CongestionEntry]:
    """Scan WiFi networks on macOS using system_profiler."""
    entries = []
    
    try:
        out = subprocess.check_output(
            ["system_profiler", "SPAirPortDataType"],
            timeout=20,
            stderr=subprocess.DEVNULL
        ).decode(errors="ignore")
        
        # First, get the current network info
        current_match = re.search(
            r"Current Network Information:\s*\n\s*(.+?):\s*\n(.*?)(?=Other Local Wi-Fi Networks:|Interfaces:|$)",
            out, re.DOTALL
        )
        
        if current_match:
            ssid = current_match.group(1).strip()
            block = current_match.group(2)
            
            channel = None
            signal = None
            
            ch_match = re.search(r"Channel:\s*(\d+)", block)
            if ch_match:
                channel = int(ch_match.group(1))
            
            sig_match = re.search(r"Signal / Noise:\s*(-?\d+)", block)
            if sig_match:
                signal = int(sig_match.group(1))
            
            entries.append(CongestionEntry(
                ssid=f"→ {ssid} (Connected)",
                bssid="Current",
                channel=channel,
                signal_dbm=signal
            ))
        
        # Now parse "Other Local Wi-Fi Networks" section
        other_match = re.search(
            r"Other Local Wi-Fi Networks:\s*\n(.*?)(?=\s{8,}\w+:|$)",
            out, re.DOTALL
        )
        
        if other_match:
            other_section = other_match.group(1)
            
            # Split into network blocks - each network name is less indented than its properties
            # Network names end with : and are followed by indented properties
            lines = other_section.split('\n')
            
            current_ssid = None
            current_channel = None
            current_signal = None
            
            for line in lines:
                stripped = line.strip()
                if not stripped:
                    continue
                
                # Check if this is a network name (ends with : and doesn't contain specific keywords)
                if stripped.endswith(':') and not any(kw in stripped for kw in ['PHY Mode:', 'Channel:', 'Network Type:', 'Security:', 'Signal']):
                    # Save previous network if exists
                    if current_ssid:
                        entries.append(CongestionEntry(
                            ssid=current_ssid,
                            bssid="-",
                            channel=current_channel,
                            signal_dbm=current_signal
                        ))
                    
                    # Start new network
                    current_ssid = stripped.rstrip(':')
                    current_channel = None
                    current_signal = None
                
                # Parse channel
                elif 'Channel:' in stripped:
                    ch_match = re.search(r'Channel:\s*(\d+)', stripped)
                    if ch_match:
                        current_channel = int(ch_match.group(1))
                
                # Parse signal
                elif 'Signal / Noise:' in stripped:
                    sig_match = re.search(r'Signal / Noise:\s*(-?\d+)', stripped)
                    if sig_match:
                        current_signal = int(sig_match.group(1))
            
            # Don't forget the last network
            if current_ssid:
                entries.append(CongestionEntry(
                    ssid=current_ssid,
                    bssid="-",
                    channel=current_channel,
                    signal_dbm=current_signal
                ))
        
        return entries
        
    except Exception as e:
        print(f"Scan error: {e}")
        return []
