from typing import List, Optional
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import networkx as nx

from app.models import Device


class TopologyView(QWidget):
    """Network topology visualization using NetworkX + Matplotlib."""
    
    def __init__(self):
        super().__init__()
        self.figure = Figure(facecolor='#1a1a2e', edgecolor='#1a1a2e')
        self.canvas = FigureCanvas(self.figure)
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)
        self.setLayout(layout)
        self.ax = self.figure.add_subplot(111)

    def update_topology(self, gateway_ip: Optional[str], devices: List[Device]):
        self.ax.clear()
        self.ax.set_facecolor('#16213e')
        self.ax.set_title("Network Topology", color='white', fontsize=14, fontweight='bold', pad=15)

        G = nx.Graph()

        # Gateway is the center node
        gateway = gateway_ip if gateway_ip else "Gateway"
        G.add_node(gateway, node_type='gateway')

        # Add devices
        for d in devices:
            # Don't add gateway as a device
            if d.ip != gateway:
                G.add_node(d.ip, node_type='device')
                G.add_edge(gateway, d.ip)

        if len(G.nodes()) <= 1:
            self.ax.text(0.5, 0.5, 'No devices discovered\n\nRun "Scan Devices (ARP)" on Dashboard', 
                        transform=self.ax.transAxes, ha='center', va='center',
                        fontsize=12, color='#888888', style='italic',
                        bbox=dict(boxstyle='round,pad=1', facecolor='#252545', edgecolor='#4a4a6a'))
            self.ax.axis("off")
            self.figure.tight_layout()
            self.canvas.draw()
            return

        # Create layout - use shell layout for star topology
        if len(G.nodes()) > 2:
            # Put gateway in center, devices around it
            pos = nx.shell_layout(G, nlist=[[gateway], [n for n in G.nodes() if n != gateway]])
        else:
            pos = nx.spring_layout(G, seed=42)
        
        # Get node lists
        gateway_nodes = [gateway]
        device_nodes = [n for n in G.nodes() if n != gateway]

        # Draw edges first (behind nodes)
        nx.draw_networkx_edges(G, pos, ax=self.ax, 
                               edge_color='#4a90d9', 
                               alpha=0.7, 
                               width=2)

        # Draw GATEWAY node - RED and LARGER
        nx.draw_networkx_nodes(G, pos, 
                               nodelist=gateway_nodes, 
                               ax=self.ax,
                               node_color='#ff4444',  # Bright red
                               node_size=1200,        # Larger
                               edgecolors='white', 
                               linewidths=3)

        # Draw device nodes - Cyan/teal
        if device_nodes:
            nx.draw_networkx_nodes(G, pos, 
                                   nodelist=device_nodes, 
                                   ax=self.ax,
                                   node_color='#4ecdc4',  # Cyan
                                   node_size=600,
                                   edgecolors='white', 
                                   linewidths=2)

        # Draw labels
        # Shorten labels for readability
        labels = {}
        for n in G.nodes():
            if n == gateway:
                labels[n] = f"GW\n{n}"
            else:
                # Show last octet more prominently
                parts = n.split('.')
                if len(parts) == 4:
                    labels[n] = f".{parts[3]}"
                else:
                    labels[n] = n
        
        nx.draw_networkx_labels(G, pos, labels, ax=self.ax, 
                                font_size=9, 
                                font_color='white', 
                                font_weight='bold')

        # Add legend
        from matplotlib.lines import Line2D
        legend_elements = [
            Line2D([0], [0], marker='o', color='w', markerfacecolor='#ff4444', 
                   markersize=15, label='Gateway/Router', linestyle='None'),
            Line2D([0], [0], marker='o', color='w', markerfacecolor='#4ecdc4', 
                   markersize=12, label=f'Devices ({len(device_nodes)})', linestyle='None')
        ]
        self.ax.legend(handles=legend_elements, loc='upper left', 
                       facecolor='#252545', edgecolor='#4a4a6a',
                       labelcolor='white', fontsize=10)

        self.ax.axis("off")
        self.figure.tight_layout()
        self.canvas.draw()
