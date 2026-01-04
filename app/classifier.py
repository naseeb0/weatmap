def classify_weather(rssi_dbm: int | None,
                     avg_latency_ms: float | None,
                     packet_loss_pct: float | None,
                     is_wifi: bool = True) -> str:
    """Rule-based WiFi Weather classification.

    Thresholds are intentionally simple for a student project and can be tuned.
    RSSI typical:
      -30 excellent, -60 good, -70 fair, -80 poor.
    
    Args:
        rssi_dbm: WiFi signal strength in dBm (None if not on WiFi)
        avg_latency_ms: Average latency to gateway in ms
        packet_loss_pct: Packet loss percentage
        is_wifi: Whether currently connected via WiFi
    
    Returns:
        Weather status string: Sunny, Cloudy, Stormy, No WiFi, or Unknown
    """
    # Not connected to WiFi - show different status
    if not is_wifi or rssi_dbm is None:
        # Still provide latency-based status when on Ethernet/VPN
        if avg_latency_ms is not None:
            if packet_loss_pct is not None and packet_loss_pct >= 10:
                return "Stormy"
            if avg_latency_ms <= 50:
                return "No WiFi"  # Good connection, just not WiFi
            elif avg_latency_ms <= 150:
                return "Cloudy"
            else:
                return "Stormy"
        return "No WiFi"
    
    if packet_loss_pct is not None and packet_loss_pct >= 10:
        return "Stormy"

    # signal state
    if rssi_dbm >= -60:
        signal_state = "good"
    elif -75 <= rssi_dbm < -60:
        signal_state = "mid"
    else:
        signal_state = "bad"

    # latency state
    if avg_latency_ms is None:
        latency_state = "mid"
    elif avg_latency_ms <= 30:
        latency_state = "good"
    elif avg_latency_ms <= 80:
        latency_state = "mid"
    else:
        latency_state = "bad"

    if signal_state == "good" and latency_state == "good":
        return "Sunny"
    if signal_state == "bad" or latency_state == "bad":
        return "Stormy"
    return "Cloudy"
