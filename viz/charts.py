from typing import List
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


class SignalChart(QWidget):
    """Real-time line chart for signal/latency metrics."""
    
    def __init__(self, title: str, y_label: str, color: str = "#00D4AA"):
        super().__init__()
        self.color = color
        self.figure = Figure(facecolor='#1a1a2e', edgecolor='#1a1a2e')
        self.canvas = FigureCanvas(self.figure)
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)
        self.setLayout(layout)

        self.ax = self.figure.add_subplot(111)
        self.title = title
        self.y_label = y_label
        self._setup()

    def _setup(self):
        self.ax.set_facecolor('#16213e')
        self.ax.set_title(self.title, color='white', fontsize=11, fontweight='bold', pad=10)
        self.ax.set_xlabel("Samples", color='#888888', fontsize=9)
        self.ax.set_ylabel(self.y_label, color='#888888', fontsize=9)
        self.ax.tick_params(colors='#666666', labelsize=8)
        self.ax.spines['bottom'].set_color('#333355')
        self.ax.spines['top'].set_color('#333355')
        self.ax.spines['left'].set_color('#333355')
        self.ax.spines['right'].set_color('#333355')
        self.ax.grid(True, alpha=0.2, color='#4a4a6a')

    def update_series(self, values: List[float | int | None], no_data_message: str = "Collecting data..."):
        self.ax.clear()
        self._setup()

        xs = [i for i, v in enumerate(values) if v is not None]
        ys = [v for v in values if v is not None]
        
        if xs and ys:
            # Plot line with gradient effect
            self.ax.plot(xs, ys, color=self.color, linewidth=2.5, marker='o', markersize=4, antialiased=True)
            self.ax.fill_between(xs, ys, alpha=0.2, color=self.color)
            
            # Set reasonable axis limits
            if ys:
                min_y, max_y = min(ys), max(ys)
                padding = max(abs(max_y - min_y) * 0.15, 5)
                self.ax.set_ylim(min_y - padding, max_y + padding)
                self.ax.set_xlim(-0.5, len(values) + 0.5)
                
            # Show current value
            if ys:
                current = ys[-1]
                self.ax.annotate(f'{current:.1f}', xy=(xs[-1], ys[-1]), 
                               xytext=(5, 5), textcoords='offset points',
                               color=self.color, fontsize=10, fontweight='bold')
        else:
            # Show placeholder text when no data
            self.ax.text(0.5, 0.5, no_data_message, 
                        transform=self.ax.transAxes, ha='center', va='center',
                        fontsize=11, color='#888888', style='italic',
                        bbox=dict(boxstyle='round,pad=0.5', facecolor='#252545', 
                                 edgecolor='#4a4a6a', alpha=0.8))
        
        self.figure.tight_layout()
        self.canvas.draw()
