from PySide6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QHBoxLayout
import pyqtgraph as pg

class PGPlotDialog(QDialog):
    def __init__(self, x, y, xlabel="X", ylabel="Y", title="Detail Plot", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(700, 500)
        layout = QVBoxLayout(self)
        # --- Plot area ---
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.plot(x, y, pen=pg.mkPen('#43D9AD', width=2), symbol='o', symbolBrush='#43D9AD')
        self.plot_widget.setLabel('bottom', xlabel)
        self.plot_widget.setLabel('left', ylabel)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.2)
        self.plot_widget.setBackground("#181828")
        for axis in ("left", "bottom"):
            self.plot_widget.getAxis(axis).setPen(pg.mkPen(color='#eee', width=1.5))
            self.plot_widget.getAxis(axis).setTextPen(pg.mkPen(color='#eee'))
        layout.addWidget(self.plot_widget, 1)
        # --- Minimize (Close) button ---
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.min_btn = QPushButton("Minimize")
        self.min_btn.setFixedWidth(96)
        self.min_btn.clicked.connect(self.accept)
        button_layout.addWidget(self.min_btn)
        layout.addLayout(button_layout)
