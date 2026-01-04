from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout, QFrame, QGridLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont


WEATHER_CONFIG = {
    "Sunny": {
        "icon": "☀️",
        "color": "#FFD700",
        "bg_start": "#2d5a1e",
        "bg_end": "#1a4010",
        "border": "#5cb85c",
        "desc": "Excellent Connection"
    },
    "Cloudy": {
        "icon": "⛅",
        "color": "#87CEEB", 
        "bg_start": "#3d4d6c",
        "bg_end": "#2a3a5c",
        "border": "#f0ad4e",
        "desc": "Fair Connection"
    },
    "Stormy": {
        "icon": "⛈️",
        "color": "#FF6B6B",
        "bg_start": "#5a2a2a",
        "bg_end": "#3a1a1a",
        "border": "#d9534f",
        "desc": "Poor Connection"
    },
    "No WiFi": {
        "icon": "📡",
        "color": "#9370DB",
        "bg_start": "#3a3a5a",
        "bg_end": "#2a2a4a",
        "border": "#6a5acd",
        "desc": "Ethernet/VPN Mode"
    },
    "Unknown": {
        "icon": "❓",
        "color": "#888888",
        "bg_start": "#404050",
        "bg_end": "#303040",
        "border": "#666666",
        "desc": "Analyzing..."
    }
}


class WeatherStatusWidget(QWidget):
    """Compact weather status display."""
    
    def __init__(self):
        super().__init__()
        self.setFixedHeight(140)
        self._build_ui()
        self.set_weather("Unknown", None, None, None)
    
    def _build_ui(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Main container
        self.container = QFrame()
        self.container.setObjectName("weatherContainer")
        
        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(20, 15, 20, 15)
        main_layout.setSpacing(20)
        
        # Left: Icon and Status
        left_section = QVBoxLayout()
        left_section.setSpacing(2)
        
        # Small title
        title = QLabel("WiFi Weather")
        title.setStyleSheet("color: #aaaaaa; font-size: 11px; background: transparent;")
        
        # Weather icon + status in a row
        status_row = QHBoxLayout()
        status_row.setSpacing(12)
        
        self.icon_label = QLabel("❓")
        icon_font = QFont()
        icon_font.setPointSize(36)
        self.icon_label.setFont(icon_font)
        self.icon_label.setStyleSheet("background: transparent;")
        
        status_text = QVBoxLayout()
        status_text.setSpacing(0)
        
        self.weather_status = QLabel("Unknown")
        status_font = QFont()
        status_font.setPointSize(24)
        status_font.setBold(True)
        self.weather_status.setFont(status_font)
        self.weather_status.setStyleSheet("background: transparent;")
        
        self.weather_desc = QLabel("Analyzing...")
        self.weather_desc.setStyleSheet("color: #aaaaaa; font-size: 12px; background: transparent;")
        
        status_text.addWidget(self.weather_status)
        status_text.addWidget(self.weather_desc)
        
        status_row.addWidget(self.icon_label)
        status_row.addLayout(status_text)
        status_row.addStretch()
        
        left_section.addWidget(title)
        left_section.addLayout(status_row)
        
        # Right: Metrics in a grid
        metrics_frame = QFrame()
        metrics_frame.setStyleSheet("background: rgba(0,0,0,0.2); border-radius: 10px;")
        metrics_layout = QGridLayout()
        metrics_layout.setContentsMargins(15, 10, 15, 10)
        metrics_layout.setSpacing(8)
        
        # Signal
        signal_icon = QLabel("📶")
        signal_icon.setStyleSheet("font-size: 16px; background: transparent;")
        signal_label = QLabel("Signal")
        signal_label.setStyleSheet("color: #888; font-size: 10px; background: transparent;")
        self.signal_value = QLabel("--")
        self.signal_value.setStyleSheet("color: #4ecdc4; font-size: 15px; font-weight: bold; background: transparent;")
        
        # Latency
        latency_icon = QLabel("⏱")
        latency_icon.setStyleSheet("font-size: 16px; background: transparent;")
        latency_label = QLabel("Latency")
        latency_label.setStyleSheet("color: #888; font-size: 10px; background: transparent;")
        self.latency_value = QLabel("--")
        self.latency_value.setStyleSheet("color: #4ecdc4; font-size: 15px; font-weight: bold; background: transparent;")
        
        # Gateway
        gateway_icon = QLabel("🌐")
        gateway_icon.setStyleSheet("font-size: 16px; background: transparent;")
        gateway_label = QLabel("Gateway")
        gateway_label.setStyleSheet("color: #888; font-size: 10px; background: transparent;")
        self.gateway_value = QLabel("--")
        self.gateway_value.setStyleSheet("color: #4a90d9; font-size: 13px; font-weight: bold; background: transparent;")
        
        # Row 0: Icons
        metrics_layout.addWidget(signal_icon, 0, 0, Qt.AlignmentFlag.AlignCenter)
        metrics_layout.addWidget(latency_icon, 0, 1, Qt.AlignmentFlag.AlignCenter)
        metrics_layout.addWidget(gateway_icon, 0, 2, Qt.AlignmentFlag.AlignCenter)
        
        # Row 1: Labels
        metrics_layout.addWidget(signal_label, 1, 0, Qt.AlignmentFlag.AlignCenter)
        metrics_layout.addWidget(latency_label, 1, 1, Qt.AlignmentFlag.AlignCenter)
        metrics_layout.addWidget(gateway_label, 1, 2, Qt.AlignmentFlag.AlignCenter)
        
        # Row 2: Values
        metrics_layout.addWidget(self.signal_value, 2, 0, Qt.AlignmentFlag.AlignCenter)
        metrics_layout.addWidget(self.latency_value, 2, 1, Qt.AlignmentFlag.AlignCenter)
        metrics_layout.addWidget(self.gateway_value, 2, 2, Qt.AlignmentFlag.AlignCenter)
        
        metrics_frame.setLayout(metrics_layout)
        
        main_layout.addLayout(left_section, 1)
        main_layout.addWidget(metrics_frame)
        
        self.container.setLayout(main_layout)
        layout.addWidget(self.container)
        self.setLayout(layout)
        
        self._apply_style("Unknown")
    
    def _apply_style(self, weather: str):
        config = WEATHER_CONFIG.get(weather, WEATHER_CONFIG["Unknown"])
        self.container.setStyleSheet(f"""
            QFrame#weatherContainer {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {config['bg_start']}, stop:1 {config['bg_end']});
                border: 2px solid {config['border']};
                border-radius: 12px;
            }}
        """)
        self.weather_status.setStyleSheet(f"color: {config['color']}; font-size: 24px; font-weight: bold; background: transparent;")
    
    def set_weather(self, weather: str, rssi: int | None, latency: float | None, gateway: str | None):
        config = WEATHER_CONFIG.get(weather, WEATHER_CONFIG["Unknown"])
        
        self.icon_label.setText(config["icon"])
        self.weather_status.setText(weather)
        self.weather_desc.setText(config["desc"])
        
        # Update metrics with color coding
        if rssi is not None:
            color = "#5cb85c" if rssi >= -60 else "#f0ad4e" if rssi >= -75 else "#d9534f"
            self.signal_value.setText(f"{rssi} dBm")
            self.signal_value.setStyleSheet(f"color: {color}; font-size: 15px; font-weight: bold; background: transparent;")
        else:
            self.signal_value.setText("N/A")
            self.signal_value.setStyleSheet("color: #666; font-size: 15px; font-weight: bold; background: transparent;")
        
        if latency is not None:
            color = "#5cb85c" if latency <= 30 else "#f0ad4e" if latency <= 80 else "#d9534f"
            self.latency_value.setText(f"{latency:.1f} ms")
            self.latency_value.setStyleSheet(f"color: {color}; font-size: 15px; font-weight: bold; background: transparent;")
        else:
            self.latency_value.setText("--")
            self.latency_value.setStyleSheet("color: #666; font-size: 15px; font-weight: bold; background: transparent;")
        
        self.gateway_value.setText(gateway if gateway else "--")
        
        self._apply_style(weather)
