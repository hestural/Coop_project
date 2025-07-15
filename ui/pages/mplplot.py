from PySide6.QtWidgets import QDialog, QVBoxLayout, QPushButton, QHBoxLayout
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import pandas as pd
import numpy as np

class MPLPlotDialog(QDialog):
    def __init__(self, x, y, xlabel="X", ylabel="Y", title="Detailed Plot", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(780, 550)
        layout = QVBoxLayout(self)

        # Create figure and canvas
        fig = Figure(figsize=(7, 4), tight_layout=True)
        self.canvas = FigureCanvas(fig)
        ax = fig.add_subplot(111)
        ax.plot(x, y, marker='o', color='#43D9AD', alpha=0.96)
        ax.set_xlabel(xlabel, fontsize=12)
        ax.set_ylabel(ylabel, fontsize=12)
        ax.set_title(title)
        ax.grid(True, linestyle=":", color="#B8DBF6", alpha=0.28)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        layout.addWidget(self.canvas, 1)

        # Minimize (Close) button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.min_btn = QPushButton("Minimize")
        self.min_btn.setFixedWidth(96)
        self.min_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.min_btn)
        layout.addLayout(btn_row)
