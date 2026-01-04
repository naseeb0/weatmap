# WiFi Weather - Network Monitor

A desktop application that monitors your WiFi network health and displays it as a "weather" status.

![WiFi Weather](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-blue)
![Python](https://img.shields.io/badge/Python-3.10%2B-green)

## Features

- 🌤️ **WiFi Weather Status** - Sunny/Cloudy/Stormy based on signal & latency
- 📊 **Real-time Charts** - Signal strength and latency over time
- 💻 **Device Discovery** - Find devices on your network (ARP scan)
- 🗺️ **Network Topology** - Visual map of connected devices
- 📶 **Nearby WiFi** - See nearby networks and their signal strength
- 📤 **Export History** - Save monitoring data to CSV

## Installation

### All Platforms

```bash
# Create virtual environment
python -m venv env

# Activate it
# Windows:
env\Scripts\activate
# macOS/Linux:
source env/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Windows Additional Setup (Optional)

For **full device scanning** capability, install Npcap:
1. Download from: https://npcap.com/
2. Run installer, check "WinPcap API-compatible Mode"
3. Restart your terminal

*Without Npcap, device scanning still works but uses ARP cache only.*

## Running the App

```bash
python main.py
```

### For Full Functionality (Admin/Root)

Some features work better with elevated privileges:

**Windows** - Right-click Command Prompt → "Run as Administrator"
```cmd
python main.py
```

**macOS/Linux**
```bash
sudo python main.py
```

## Usage

1. **Dashboard** - Click "Refresh Once" or "Start Forecast" to monitor WiFi
2. **Devices** - Click "Scan Devices (ARP)" to discover network devices
3. **Topology** - Visual map updates after device scan
4. **Nearby WiFi** - Click "Scan Nearby Networks" to see WiFi networks

## Weather Status Meanings

| Status | Signal | Latency | Meaning |
|--------|--------|---------|---------|
| ☀️ Sunny | > -60 dBm | < 30ms | Excellent connection |
| ⛅ Cloudy | -60 to -75 dBm | 30-80ms | Fair connection |
| ⛈️ Stormy | < -75 dBm | > 80ms | Poor connection |
| 📡 No WiFi | N/A | Any | Connected via Ethernet/VPN |

## Requirements

- Python 3.10+
- PyQt6
- matplotlib
- networkx
- scapy (optional, for full ARP scanning)

## Troubleshooting

**"No devices found"**
- Run as Administrator/root
- On Windows, install Npcap
- Check your subnet CIDR is correct

**"No WiFi networks found" (macOS)**
- macOS redacts network names for privacy
- Signal strength still works

**Charts not updating**
- Click "Start Forecast" to enable continuous monitoring

## License

MIT License - Free for educational use.
