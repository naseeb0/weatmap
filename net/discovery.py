import subprocess
import re
import platform
from typing import List, Optional
from app.models import Device


def arp_scan(cidr: str, timeout: int = 5) -> List[Device]:
    """
    Scan for devices on the network.
    Tries multiple methods - ARP cache first (fast), then active scan if needed.
    
    Note: On Windows, full ARP scanning requires Npcap to be installed.
    Download from: https://npcap.com/
    """
    system = platform.system().lower()
    
    # Method 1: Get devices from ARP cache (instant, no privileges needed)
    devices = _get_arp_cache_devices()
    
    # Method 2: Try ping sweep + ARP cache (works without root)
    if len(devices) < 3:  # If we found very few devices, try ping sweep
        ping_devices = _ping_sweep_scan(cidr, timeout)
        # Merge results
        existing_ips = {d.ip for d in devices}
        for d in ping_devices:
            if d.ip not in existing_ips:
                devices.append(d)
    
    # Method 3: Try scapy if available and we have few devices (requires root)
    if len(devices) < 2:
        try:
            scapy_devices = _scapy_arp_scan(cidr, timeout)
            existing_ips = {d.ip for d in devices}
            for d in scapy_devices:
                if d.ip not in existing_ips:
                    devices.append(d)
        except Exception:
            pass  # Scapy may fail without root privileges
    
    # Sort by IP
    devices.sort(key=lambda d: tuple(int(x) for x in d.ip.split('.')))
    return devices


def _get_arp_cache_devices() -> List[Device]:
    """Get devices from system ARP cache (instant, no privileges needed)."""
    devices = []
    system = platform.system().lower()
    
    try:
        if "darwin" in system or "linux" in system:
            out = subprocess.check_output(
                ["arp", "-a"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            
            # Parse ARP output: hostname (ip) at mac on interface
            for line in out.splitlines():
                # macOS/Linux format: hostname (192.168.1.1) at aa:bb:cc:dd:ee:ff on en0
                m = re.search(r'\((\d+\.\d+\.\d+\.\d+)\)\s+at\s+([0-9a-fA-F:]+)', line)
                if m:
                    ip = m.group(1)
                    mac = m.group(2)
                    if mac != "(incomplete)" and mac != "ff:ff:ff:ff:ff:ff":
                        # Try to get hostname
                        hostname = None
                        hm = re.match(r'^(\S+)\s+\(', line)
                        if hm and hm.group(1) != "?":
                            hostname = hm.group(1)
                        devices.append(Device(ip=ip, mac=mac, hostname=hostname))
        
        elif "windows" in system:
            out = subprocess.check_output(
                ["arp", "-a"],
                timeout=3,
                stderr=subprocess.DEVNULL
            ).decode(errors="ignore")
            
            for line in out.splitlines():
                # Windows format: 192.168.1.1     aa-bb-cc-dd-ee-ff     dynamic
                m = re.search(r'(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]+)', line)
                if m:
                    ip = m.group(1)
                    mac = m.group(2).replace("-", ":")
                    if mac != "ff:ff:ff:ff:ff:ff":
                        devices.append(Device(ip=ip, mac=mac))
    
    except Exception:
        pass
    
    return devices


def _ping_sweep_scan(cidr: str, timeout: int = 5) -> List[Device]:
    """
    Quick ping sweep to discover devices, then check ARP cache.
    Works without root privileges.
    """
    devices = []
    
    # Parse CIDR to get base IP and range
    try:
        base_ip, prefix = cidr.split("/")
        prefix = int(prefix)
        
        # Only do ping sweep for /24 or smaller
        if prefix < 24:
            prefix = 24  # Limit to 256 hosts max
        
        # Calculate IP range
        ip_parts = [int(x) for x in base_ip.split(".")]
        
        # For /24, scan .1 to .254
        if prefix >= 24:
            hosts_to_scan = list(range(1, 255))
            # Limit to first 50 for speed
            hosts_to_scan = hosts_to_scan[:50]
            
            base = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}"
            
            system = platform.system().lower()
            
            # Ping multiple hosts in parallel using subprocess
            import concurrent.futures
            
            def ping_host(host_num):
                ip = f"{base}.{host_num}"
                try:
                    if "windows" in system:
                        cmd = ["ping", "-n", "1", "-w", "500", ip]
                    else:
                        cmd = ["ping", "-c", "1", "-W", "1", ip]
                    
                    result = subprocess.run(
                        cmd,
                        capture_output=True,
                        timeout=2
                    )
                    return ip if result.returncode == 0 else None
                except Exception:
                    return None
            
            # Run pings in parallel (fast)
            with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
                futures = {executor.submit(ping_host, h): h for h in hosts_to_scan}
                
                # Wait with timeout
                done, _ = concurrent.futures.wait(
                    futures, 
                    timeout=timeout,
                    return_when=concurrent.futures.ALL_COMPLETED
                )
            
            # Now get updated ARP cache
            devices = _get_arp_cache_devices()
    
    except Exception:
        pass
    
    return devices


def _scapy_arp_scan(cidr: str, timeout: int = 3) -> List[Device]:
    """ARP scan using scapy (requires root/admin privileges)."""
    try:
        from scapy.all import ARP, Ether, srp, conf
        
        # Suppress scapy warnings
        conf.verb = 0
        
        pkt = Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=cidr)
        answered, _ = srp(pkt, timeout=timeout, verbose=False)

        devices: List[Device] = []
        for _, recv in answered:
            devices.append(Device(ip=recv.psrc, mac=recv.hwsrc))

        return devices
    except ImportError:
        return []
    except Exception:
        return []


def get_device_hostname(ip: str) -> Optional[str]:
    """Try to resolve hostname for an IP."""
    try:
        import socket
        hostname, _, _ = socket.gethostbyaddr(ip)
        return hostname
    except Exception:
        return None
