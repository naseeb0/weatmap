import time
import csv
from typing import List, Optional, Any
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QTimer, pyqtSignal, QObject, Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit,
    QTabWidget, QFileDialog, QTableWidget, QTableWidgetItem, QMessageBox,
    QFrame, QHeaderView
)
from PyQt6.QtGui import QFont

from app.models import Device, MetricsSnapshot, CongestionEntry
from app.classifier import classify_weather
from app.utils import get_default_gateway

from net.discovery import arp_scan
from net.metrics import ping_once
from net.wifi_signal import get_wifi_rssi_dbm, is_wifi_connected
from net.portscan import nmap_quick_scan
from net.congestion import scan_congestion

from viz.charts import SignalChart
from viz.topology import TopologyView
from viz.weather_widget import WeatherStatusWidget


# Dark theme stylesheet
DARK_STYLE = """
QWidget {
    background-color: #1a1a2e;
    color: #e0e0e0;
    font-family: 'Segoe UI', 'SF Pro Display', Arial, sans-serif;
}
QTabWidget::pane {
    border: 1px solid #333355;
    border-radius: 8px;
    background: #16213e;
}
QTabBar::tab {
    background: #252545;
    color: #888888;
    padding: 10px 20px;
    margin-right: 2px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: bold;
}
QTabBar::tab:selected {
    background: #16213e;
    color: #4ecdc4;
    border-bottom: 2px solid #4ecdc4;
}
QTabBar::tab:hover {
    background: #2a2a4a;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #4a90d9, stop:1 #357abd);
    color: white;
    border: none;
    padding: 10px 20px;
    border-radius: 6px;
    font-weight: bold;
    font-size: 12px;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #5a9fe9, stop:1 #4a8acd);
}
QPushButton:pressed {
    background: #2a6aad;
}
QPushButton:disabled {
    background: #444466;
    color: #666666;
}
QLineEdit {
    background: #252545;
    border: 2px solid #333355;
    border-radius: 6px;
    padding: 8px 12px;
    color: white;
    font-size: 13px;
}
QLineEdit:focus {
    border-color: #4ecdc4;
}
QTableWidget {
    background: #16213e;
    border: 1px solid #333355;
    border-radius: 8px;
    gridline-color: #333355;
}
QTableWidget::item {
    padding: 8px;
    border-bottom: 1px solid #252545;
}
QTableWidget::item:selected {
    background: #3a5a8a;
}
QHeaderView::section {
    background: #252545;
    color: #4ecdc4;
    padding: 10px;
    border: none;
    font-weight: bold;
}
QLabel {
    color: #e0e0e0;
}
"""


class WorkerSignals(QObject):
    """Signals for marshalling thread results back to main thread."""
    scan_done = pyqtSignal(object, object)
    ping_done = pyqtSignal(object)
    portscan_done = pyqtSignal(str, object)
    congestion_done = pyqtSignal(object, object)


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("📡 WiFi Weather - Network Monitor")
        self.resize(1200, 800)
        self.setStyleSheet(DARK_STYLE)

        self.executor = ThreadPoolExecutor(max_workers=4)
        
        # Signals for thread-safe GUI updates
        self.signals = WorkerSignals()
        self.signals.scan_done.connect(self._handle_scan_done)
        self.signals.ping_done.connect(self._apply_ping_results)
        self.signals.portscan_done.connect(self._handle_portscan_done)
        self.signals.congestion_done.connect(self._handle_congestion_done)

        # State
        self.devices: List[Device] = []
        self.history: List[MetricsSnapshot] = []
        self.congestion: List[CongestionEntry] = []
        self.gateway_ip: Optional[str] = get_default_gateway()

        # Tabs
        self.tabs = QTabWidget()
        self.tab_dashboard = QWidget()
        self.tab_devices = QWidget()
        self.tab_topology = QWidget()
        self.tab_congestion = QWidget()

        self.tabs.addTab(self.tab_dashboard, "🏠 Dashboard")
        self.tabs.addTab(self.tab_devices, "💻 Devices")
        self.tabs.addTab(self.tab_topology, "🗺️ Topology")
        self.tabs.addTab(self.tab_congestion, "📶 Nearby WiFi")

        root = QVBoxLayout()
        root.setContentsMargins(10, 10, 10, 10)
        root.addWidget(self.tabs)
        self.setLayout(root)

        self._build_dashboard()
        self._build_devices()
        self._build_topology()
        self._build_congestion()

        # Timers (not started by default)
        self.monitor_timer = QTimer()
        self.monitor_timer.setInterval(3000)  # 3 seconds interval
        self.monitor_timer.timeout.connect(self._tick_monitor)
        
        self.monitoring_active = False

        # First refresh (one-time, not continuous)
        self._update_topology_view()
        self._refresh_once()  # Do one initial reading

    # ---------------- Dashboard ----------------
    def _build_dashboard(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)

        # Weather status widget (main visual)
        self.weather_widget = WeatherStatusWidget()
        layout.addWidget(self.weather_widget)

        # Forecast control row
        forecast_controls = QFrame()
        forecast_controls.setStyleSheet("""
            QFrame {
                background: #1e3a5f;
                border-radius: 10px;
                border: 1px solid #2a5a8f;
            }
        """)
        forecast_layout = QHBoxLayout()
        forecast_layout.setContentsMargins(15, 12, 15, 12)
        
        self.forecast_status = QLabel("⏸️ Monitoring Paused")
        self.forecast_status.setStyleSheet("color: #f0ad4e; font-weight: bold; font-size: 13px;")
        
        self.start_btn = QPushButton("▶️ Start Forecast")
        self.start_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5cb85c, stop:1 #449d44);
                padding: 12px 24px;
                font-size: 13px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6cc86c, stop:1 #5aad5a);
            }
        """)
        
        self.stop_btn = QPushButton("⏹️ Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #d9534f, stop:1 #c9302c);
                padding: 12px 24px;
                font-size: 13px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #e9635f, stop:1 #d9403c);
            }
            QPushButton:disabled {
                background: #444466;
            }
        """)
        
        self.refresh_once_btn = QPushButton("🔄 Refresh Once")
        self.refresh_once_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5bc0de, stop:1 #46b8da);
                padding: 12px 20px;
                font-size: 13px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6bd0ee, stop:1 #56c8ea);
            }
        """)
        
        forecast_layout.addWidget(self.forecast_status)
        forecast_layout.addStretch()
        forecast_layout.addWidget(self.refresh_once_btn)
        forecast_layout.addWidget(self.start_btn)
        forecast_layout.addWidget(self.stop_btn)
        forecast_controls.setLayout(forecast_layout)
        layout.addWidget(forecast_controls)

        # Device scan controls row
        controls = QFrame()
        controls.setStyleSheet("""
            QFrame {
                background: #252545;
                border-radius: 10px;
                padding: 10px;
            }
        """)
        controls_layout = QHBoxLayout()
        controls_layout.setContentsMargins(15, 10, 15, 10)
        
        # Auto-detect subnet from gateway
        default_cidr = "192.168.1.0/24"
        if self.gateway_ip:
            parts = self.gateway_ip.split(".")
            if len(parts) == 4:
                default_cidr = f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
        self.cidr_input = QLineEdit(default_cidr)
        self.cidr_input.setPlaceholderText("Enter subnet CIDR...")
        self.cidr_input.setMinimumWidth(200)
        
        self.scan_btn = QPushButton("🔍 Scan Devices (ARP)")
        self.export_btn = QPushButton("💾 Export History")
        self.export_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5cb85c, stop:1 #449d44);
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6cc86c, stop:1 #5aad5a);
            }
        """)
        
        controls_layout.addWidget(QLabel("Subnet:"))
        controls_layout.addWidget(self.cidr_input)
        controls_layout.addWidget(self.scan_btn)
        controls_layout.addStretch()
        controls_layout.addWidget(self.export_btn)
        controls.setLayout(controls_layout)
        layout.addWidget(controls)

        # Charts row
        charts = QHBoxLayout()
        charts.setSpacing(15)
        self.signal_chart = SignalChart("WiFi Signal Strength", "RSSI (dBm)", "#4ecdc4")
        self.latency_chart = SignalChart("Network Latency", "Latency (ms)", "#ff6b6b")
        charts.addWidget(self.signal_chart, 1)
        charts.addWidget(self.latency_chart, 1)
        layout.addLayout(charts)

        self.tab_dashboard.setLayout(layout)

        # Connect signals
        self.scan_btn.clicked.connect(self._on_scan_clicked)
        self.export_btn.clicked.connect(self._on_export_csv)
        self.start_btn.clicked.connect(self._start_monitoring)
        self.stop_btn.clicked.connect(self._stop_monitoring)
        self.refresh_once_btn.clicked.connect(self._refresh_once)

    def _on_export_csv(self):
        if not self.history:
            QMessageBox.information(self, "No Data", "No history data to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "wifi_weather_history.csv", "CSV Files (*.csv)")
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["timestamp", "rssi_dbm", "avg_latency_ms", "packet_loss_pct", "weather"])
                for h in self.history:
                    w.writerow([h.timestamp, h.rssi_dbm, h.avg_latency_ms, h.packet_loss_pct, h.weather])
            QMessageBox.information(self, "Exported", "History exported successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    # ---------------- Devices ----------------
    def _build_devices(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)

        # Info label
        info = QLabel("💡 Run ARP scan from Dashboard to discover devices on your network")
        info.setStyleSheet("color: #888888; font-style: italic; padding: 10px;")
        layout.addWidget(info)

        # Buttons
        btns = QHBoxLayout()
        self.refresh_ping_btn = QPushButton("📡 Ping All Devices")
        self.portscan_btn = QPushButton("🔓 Quick Port Scan (Selected)")
        self.portscan_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #f0ad4e, stop:1 #ec971f);
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ffbd5e, stop:1 #fca72f);
            }
        """)
        btns.addWidget(self.refresh_ping_btn)
        btns.addWidget(self.portscan_btn)
        btns.addStretch()

        self.devices_table = QTableWidget(0, 5)
        self.devices_table.setHorizontalHeaderLabels(["IP Address", "MAC Address", "RTT (ms)", "Hostname", "Open Ports"])
        self.devices_table.setSortingEnabled(True)
        self.devices_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.devices_table.verticalHeader().setVisible(False)  # Hide row numbers
        self.devices_table.setAlternatingRowColors(True)
        self.devices_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.devices_table.setStyleSheet("""
            QTableWidget {
                alternate-background-color: #1e2a4a;
                selection-background-color: #3a5a8a;
            }
            QTableWidget::item {
                padding: 5px;
            }
        """)

        layout.addLayout(btns)
        layout.addWidget(self.devices_table)
        self.tab_devices.setLayout(layout)

        self.refresh_ping_btn.clicked.connect(self._on_ping_all)
        self.portscan_btn.clicked.connect(self._on_portscan_selected)

    def _set_devices_table(self):
        self.devices_table.setSortingEnabled(False)
        self.devices_table.setRowCount(len(self.devices))
        for r, d in enumerate(self.devices):
            self.devices_table.setItem(r, 0, QTableWidgetItem(d.ip))
            self.devices_table.setItem(r, 1, QTableWidgetItem(d.mac))
            self.devices_table.setItem(r, 2, QTableWidgetItem("" if d.rtt_ms is None else f"{d.rtt_ms:.1f}"))
            self.devices_table.setItem(r, 3, QTableWidgetItem(d.hostname or ""))
            self.devices_table.setItem(r, 4, QTableWidgetItem(d.open_ports or ""))
        self.devices_table.setSortingEnabled(True)

    def _on_ping_all(self):
        if not self.devices:
            QMessageBox.information(self, "No Devices", "Run ARP scan first.")
            return
        
        self.refresh_ping_btn.setEnabled(False)
        self.refresh_ping_btn.setText("🔄 Pinging...")
        
        # Create a copy of device IPs to ping
        ips_to_ping = [d.ip for d in self.devices]
        
        def job():
            out = []
            for ip in ips_to_ping:
                try:
                    rtt = ping_once(ip)
                    out.append((ip, rtt))
                except Exception:
                    out.append((ip, None))
            return out
        
        fut = self.executor.submit(job)
        def done(f):
            result = f.result() if not f.exception() else None
            self.signals.ping_done.emit(result)
        fut.add_done_callback(done)

    def _apply_ping_results(self, results):
        # Re-enable button
        self.refresh_ping_btn.setEnabled(True)
        self.refresh_ping_btn.setText("📡 Ping All Devices")
        
        if not results:
            QMessageBox.warning(self, "Ping Failed", "Could not ping devices.")
            return
        
        ip_to_rtt = {ip: rtt for ip, rtt in results}
        for d in self.devices:
            d.rtt_ms = ip_to_rtt.get(d.ip)
        self._set_devices_table()
        
        # Count successful pings
        success = sum(1 for _, rtt in results if rtt is not None)
        QMessageBox.information(self, "Ping Complete", f"Pinged {success}/{len(results)} devices successfully!")

    def _on_portscan_selected(self):
        row = self.devices_table.currentRow()
        if row < 0 or row >= len(self.devices):
            QMessageBox.information(self, "Select a device", "Select a device row first.")
            return
        ip_item = self.devices_table.item(row, 0)
        if not ip_item:
            return
        ip = ip_item.text().strip()
        if not ip:
            return

        self.portscan_btn.setEnabled(False)
        self.portscan_btn.setText("🔄 Scanning...")

        def job():
            return nmap_quick_scan(ip)

        fut = self.executor.submit(job)
        def done(f):
            result = None if f.exception() else f.result()
            self.signals.portscan_done.emit(ip, result)
        fut.add_done_callback(done)

    def _handle_portscan_done(self, ip, result):
        self.portscan_btn.setEnabled(True)
        self.portscan_btn.setText("🔓 Quick Port Scan (Selected)")
        for d in self.devices:
            if d.ip == ip:
                d.open_ports = result or "nmap not available / scan failed"
                break
        self._set_devices_table()

    # ---------------- Topology ----------------
    def _build_topology(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)
        
        self.topology_view = TopologyView()
        self.topology_refresh_btn = QPushButton("🔄 Refresh Topology")
        
        layout.addWidget(self.topology_refresh_btn)
        layout.addWidget(self.topology_view, 1)
        self.tab_topology.setLayout(layout)
        self.topology_refresh_btn.clicked.connect(self._update_topology_view)

    def _update_topology_view(self):
        self.gateway_ip = self.gateway_ip or get_default_gateway()
        self.topology_view.update_topology(self.gateway_ip, self.devices)
    # ---------------- Monitoring Controls ----------------
    def _start_monitoring(self):
        """Start continuous weather monitoring."""
        self.monitoring_active = True
        self.monitor_timer.start()
        
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.forecast_status.setText("🔴 LIVE - Monitoring Active")
        self.forecast_status.setStyleSheet("color: #5cb85c; font-weight: bold; font-size: 13px;")
    
    def _stop_monitoring(self):
        """Stop continuous weather monitoring."""
        self.monitoring_active = False
        self.monitor_timer.stop()
        
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.forecast_status.setText("⏸️ Monitoring Paused")
        self.forecast_status.setStyleSheet("color: #f0ad4e; font-weight: bold; font-size: 13px;")
    
    def _refresh_once(self):
        """Do a single weather reading without continuous monitoring."""
        self.refresh_once_btn.setEnabled(False)
        self.refresh_once_btn.setText("🔄 Reading...")
        
        # Run the tick once
        self._tick_monitor()
        
        # Re-enable button after a short delay
        QTimer.singleShot(1000, lambda: self._finish_refresh_once())
    
    def _finish_refresh_once(self):
        self.refresh_once_btn.setEnabled(True)
        self.refresh_once_btn.setText("🔄 Refresh Once")

    # ---------------- Actions / Timers ----------------
    def _on_scan_clicked(self):
        cidr = self.cidr_input.text().strip()
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText("🔄 Scanning network...")
        
        def job():
            # Run scan with timeout protection
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as scan_executor:
                future = scan_executor.submit(arp_scan, cidr)
                try:
                    return future.result(timeout=15)  # 15 second max timeout
                except concurrent.futures.TimeoutError:
                    return []  # Return empty on timeout
        
        fut = self.executor.submit(job)
        def done(f):
            exc = f.exception()
            result = None if exc else f.result()
            self.signals.scan_done.emit(result, exc)
        fut.add_done_callback(done)

    def _handle_scan_done(self, result, exception):
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText("🔍 Scan Devices (ARP)")
        if exception:
            QMessageBox.warning(self, "Scan Issue", f"Scan encountered an error: {str(exception)}\n\nTry running with sudo for full ARP scanning.")
            return
        self.devices = result or []
        self._set_devices_table()
        self._update_topology_view()
        
        # Show result message
        if self.devices:
            count = len(self.devices)
            QMessageBox.information(self, "Scan Complete", f"Found {count} device(s) on the network!")
        else:
            QMessageBox.information(self, "Scan Complete", "No devices found.\n\nTips:\n• Check your subnet CIDR is correct\n• Try running with sudo for full scan\n• Some networks block ARP requests")

    def _tick_monitor(self):
        # Check WiFi connection status
        wifi_connected = is_wifi_connected()
        
        # RSSI (only available on WiFi)
        rssi = get_wifi_rssi_dbm() if wifi_connected else None

        # Latency: prefer gateway for "local health"
        self.gateway_ip = self.gateway_ip or get_default_gateway()
        target = self.gateway_ip or "1.1.1.1"
        rtt = ping_once(target)
        avg_latency = rtt
        loss = 100.0 if rtt is None else 0.0

        weather = classify_weather(rssi, avg_latency, loss, is_wifi=wifi_connected)

        # Update weather widget
        self.weather_widget.set_weather(weather, rssi, avg_latency, self.gateway_ip)

        self.history.append(MetricsSnapshot(time.time(), rssi, avg_latency, loss, weather))
        self.history = self.history[-120:]

        # Update charts with appropriate messages
        if wifi_connected:
            self.signal_chart.update_series([h.rssi_dbm for h in self.history])
        else:
            self.signal_chart.update_series([h.rssi_dbm for h in self.history], 
                                           no_data_message="Not connected to WiFi\n\nConnect to WiFi to see signal strength")
        
        self.latency_chart.update_series([h.avg_latency_ms for h in self.history])

    # ---------------- Nearby WiFi / Congestion ----------------
    def _build_congestion(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        
        # Header
        header = QLabel("📶 Nearby WiFi Networks")
        header.setStyleSheet("font-size: 16px; font-weight: bold; color: #4ecdc4; padding: 10px;")
        
        self.cong_label = QLabel("Click 'Scan' to discover nearby WiFi networks and their signal strength.")
        self.cong_label.setStyleSheet("font-size: 12px; color: #888; padding: 5px 10px;")
        
        self.cong_refresh_btn = QPushButton("🔍 Scan Nearby Networks")
        self.cong_refresh_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #5bc0de, stop:1 #46b8da);
                padding: 12px 30px;
                font-size: 14px;
                font-weight: bold;
            }
        """)
        
        self.cong_table = QTableWidget(0, 4)
        self.cong_table.setHorizontalHeaderLabels(["Network Name (SSID)", "BSSID", "Channel", "Signal Strength"])
        self.cong_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.cong_table.verticalHeader().setVisible(False)
        self.cong_table.setAlternatingRowColors(True)
        self.cong_table.setStyleSheet("""
            QTableWidget {
                alternate-background-color: #1e2a4a;
            }
        """)
        
        layout.addWidget(header)
        layout.addWidget(self.cong_label)
        layout.addWidget(self.cong_refresh_btn)
        layout.addWidget(self.cong_table, 1)
        self.tab_congestion.setLayout(layout)
        self.cong_refresh_btn.clicked.connect(self._scan_congestion)

    def _set_congestion_table(self):
        self.cong_table.setRowCount(len(self.congestion))
        for r, e in enumerate(self.congestion):
            # SSID
            ssid_item = QTableWidgetItem(e.ssid or "(Hidden)")
            if e.ssid and e.ssid.startswith("→"):
                ssid_item.setForeground(Qt.GlobalColor.green)
            self.cong_table.setItem(r, 0, ssid_item)
            
            # BSSID
            self.cong_table.setItem(r, 1, QTableWidgetItem(e.bssid or "-"))
            
            # Channel
            ch_text = str(e.channel) if e.channel else "-"
            self.cong_table.setItem(r, 2, QTableWidgetItem(ch_text))
            
            # Signal strength with color coding
            if e.signal_dbm is not None:
                signal_text = f"{e.signal_dbm} dBm"
                signal_item = QTableWidgetItem(signal_text)
                if e.signal_dbm >= -50:
                    signal_item.setForeground(Qt.GlobalColor.green)
                elif e.signal_dbm >= -70:
                    signal_item.setForeground(Qt.GlobalColor.yellow)
                else:
                    signal_item.setForeground(Qt.GlobalColor.red)
            else:
                signal_item = QTableWidgetItem("-")
            self.cong_table.setItem(r, 3, signal_item)

    def _scan_congestion(self):
        self.cong_refresh_btn.setEnabled(False)
        self.cong_refresh_btn.setText("🔄 Scanning...")
        self.cong_label.setText("Scanning nearby networks...")
        
        def job():
            return scan_congestion()
        
        fut = self.executor.submit(job)
        def done(f):
            exc = f.exception()
            result = None if exc else f.result()
            self.signals.congestion_done.emit(result, exc)
        fut.add_done_callback(done)

    def _handle_congestion_done(self, result, exception):
        self.cong_refresh_btn.setEnabled(True)
        self.cong_refresh_btn.setText("🔍 Scan Nearby Networks")
        
        if exception:
            self.cong_label.setText("❌ Scan failed. Try again.")
            self.congestion = []
            self._set_congestion_table()
            return
        
        self.congestion = result or []
        if not self.congestion:
            self.cong_label.setText("No networks found. Your WiFi adapter may not support scanning.")
        else:
            self.cong_label.setText(f"✅ Found {len(self.congestion)} nearby WiFi network(s)")
        self._set_congestion_table()
