import subprocess
import socket
from typing import Optional, List
from concurrent.futures import ThreadPoolExecutor, as_completed


# Common ports to scan when nmap is not available
COMMON_PORTS = [
    (22, "SSH"),
    (80, "HTTP"),
    (443, "HTTPS"),
    (21, "FTP"),
    (23, "Telnet"),
    (25, "SMTP"),
    (53, "DNS"),
    (110, "POP3"),
    (143, "IMAP"),
    (3389, "RDP"),
    (8080, "HTTP-Alt"),
    (3306, "MySQL"),
    (5432, "PostgreSQL"),
    (6379, "Redis"),
    (27017, "MongoDB"),
]


def nmap_quick_scan(ip: str) -> Optional[str]:
    """Quick port scan - tries nmap first, falls back to socket scan."""
    
    # Try nmap first (more comprehensive)
    result = _try_nmap_scan(ip)
    if result is not None:
        return result
    
    # Fallback to basic socket scan
    return _socket_scan(ip)


def _try_nmap_scan(ip: str) -> Optional[str]:
    """Try nmap scan if available."""
    try:
        out = subprocess.check_output(
            ["nmap", "-F", "-T4", ip],
            stderr=subprocess.STDOUT,
            timeout=30
        ).decode(errors="ignore")
        
        lines = []
        capture = False
        for line in out.splitlines():
            if line.strip().startswith("PORT"):
                capture = True
                continue
            if capture:
                if line.strip() == "" or line.startswith("Nmap done"):
                    break
                if " open " in line:
                    lines.append(line.strip())
        
        if lines:
            return "; ".join(lines[:8])
        return "No open ports (nmap fast scan)"
    
    except FileNotFoundError:
        # nmap not installed
        return None
    except subprocess.TimeoutExpired:
        return "Scan timed out"
    except Exception:
        return None


def _socket_scan(ip: str) -> str:
    """Basic port scan using sockets (no nmap required)."""
    open_ports: List[str] = []
    
    def check_port(port_info):
        port, name = port_info
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1)
            result = sock.connect_ex((ip, port))
            sock.close()
            if result == 0:
                return f"{port}/{name}"
            return None
        except Exception:
            return None
    
    # Scan ports in parallel
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(check_port, p): p for p in COMMON_PORTS}
        for future in as_completed(futures, timeout=15):
            try:
                result = future.result()
                if result:
                    open_ports.append(result)
            except Exception:
                pass
    
    if open_ports:
        return "Open: " + ", ".join(sorted(open_ports))
    return "No common ports open"


def is_nmap_available() -> bool:
    """Check if nmap is installed."""
    try:
        subprocess.run(
            ["nmap", "--version"],
            capture_output=True,
            timeout=5
        )
        return True
    except Exception:
        return False
