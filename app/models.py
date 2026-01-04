from dataclasses import dataclass
from typing import Optional, List, Dict

@dataclass
class Device:
    ip: str
    mac: str
    hostname: Optional[str] = None
    rtt_ms: Optional[float] = None
    open_ports: Optional[str] = None  # brief text summary

@dataclass
class MetricsSnapshot:
    timestamp: float
    rssi_dbm: Optional[int]
    avg_latency_ms: Optional[float]
    packet_loss_pct: Optional[float]
    weather: str

@dataclass
class CongestionEntry:
    ssid: str
    bssid: str
    channel: Optional[int]
    signal_dbm: Optional[int]
