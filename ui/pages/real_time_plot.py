from PySide6.QtWidgets import QWidget, QVBoxLayout
import pyqtgraph as pg

class RealTimePlotPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.plot_widget = pg.PlotWidget(title="Live Electrochemical Data")
        self.plot_widget.setLabel('left', 'Voltage (V)')
        self.plot_widget.setLabel('bottom', 'Time (s)')
        layout.addWidget(self.plot_widget)
        self.setLayout(layout)
