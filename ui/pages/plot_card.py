import os
import pandas as pd
import numpy as np

from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QLabel, QComboBox, QPushButton
from PySide6.QtGui import QIcon, QPixmap, QImage, QCursor
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QMessageBox

import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
from io import BytesIO
from ui.pages.mplplot import MPLPlotDialog
import qtawesome as qta
import sys, os

class PlotCard(QFrame):
    changed = Signal()

    def __init__(self, file_path, remove_callback=None, x_init=None, y_init=None):
        super().__init__()
        self.file_path = file_path
        self.remove_callback = remove_callback
        self.setStyleSheet("""
            QFrame {
                background: #21213a;
                border-radius: 18px;
                border: 1.5px solid #2e2e48;
            }
            QComboBox {
                background: #292942;
                color: #eee;
                border-radius: 7px;
                padding: 3px 10px;
                font-size: 13px;
                border: 1px solid #38385A;
            }
            QComboBox QAbstractItemView {
                background: #232338;
                color: #eee;
                selection-background-color: #353556;
                selection-color: #FFB14C;
                border-radius: 6px;
            }
            QPushButton {
                background: #353556;
                color: #fff;
                border-radius: 8px;
                font-size: 13px;
                padding: 5px 6px;
            }
            QPushButton:hover {
                background: #555576;
                color: #FFB14C;
            }
        """)
        self.setMinimumWidth(340)
        self.setMaximumWidth(420)
        self.setMinimumHeight(260)
        self.setMaximumHeight(600)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(12)

        # Top info and close
        hl = QHBoxLayout()
        fname = os.path.basename(file_path)
        label = QLabel(f"<b>{fname}</b>")
        label.setStyleSheet("color: #FFC864; font-size: 15px;")
        hl.addWidget(label)
        hl.addStretch()
        close_btn = QPushButton(QIcon(qta.icon('fa5s.times', color = '#ffffff')), "")
        close_btn.setToolTip("Close card")
        close_btn.setFixedSize(24, 24)
        close_btn.setIconSize(close_btn.size())
        close_btn.clicked.connect(self.remove_self)
        hl.addWidget(close_btn)
        lay.addLayout(hl)

        # Load CSV/Excel
        try:
            if file_path.endswith(('.xls', '.xlsx')):
                df = pd.read_excel(file_path)
            else:
                df = pd.read_csv(file_path)
        except Exception as e:
            lay.addWidget(QLabel(f"<font color=red>Could not load file:<br>{e}</font>"))
            return

        self.df = df
        df.columns = df.columns.map(str)
        columns = list(df.columns)
        if len(columns) < 2:
            lay.addWidget(QLabel("File needs at least two columns."))
            return

        # X/Y selector
        xy_lay = QHBoxLayout()
        xy_lay.addWidget(QLabel("<b>X:</b>"))
        self.xbox = QComboBox()
        self.xbox.addItems(columns)
        xy_lay.addWidget(self.xbox)
        xy_lay.addWidget(QLabel("<b>Y:</b>"))
        self.ybox = QComboBox()
        self.ybox.addItems(columns)
        self.ybox.setCurrentIndex(1 if len(columns) > 1 else 0)
        for box, initial in ((self.xbox, x_init), (self.ybox, y_init)):
            if initial in columns:
                box.setCurrentText(initial)
            box.currentIndexChanged.connect(lambda _: self.changed.emit())
        xy_lay.addWidget(self.ybox)
        plot_btn = QPushButton("Plot")
        plot_btn.clicked.connect(self.plot)
        xy_lay.addWidget(plot_btn)
        lay.addLayout(xy_lay)

        self.preview = QLabel()
        self.preview.setCursor(QCursor(Qt.PointingHandCursor))
        self.preview.setToolTip("Preview of first 300 rows. Click to enlarge full dataset")
        self.preview.setStyleSheet("color:#99a; font-size:13px; background:#252546; border-radius:11px; min-height:120px;")
        self.preview.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.preview, 1)
        self.preview.mousePressEvent = self.open_large_plot

        # Export/Stats buttons
        action_bar = QHBoxLayout()
        export_btn = QPushButton(QIcon(self.resource_path("ui/pages/assets/export.svg")), "")
        export_btn.setToolTip("Export plot")
        export_btn.setFixedSize(26, 26)
        export_btn.clicked.connect(self.export_plot)
        stats_btn = QPushButton(QIcon(self.resource_path("ui/pages/assets/stats.svg")), "")
        stats_btn.setToolTip("Show basic stats")
        stats_btn.setFixedSize(26, 26)
        stats_btn.clicked.connect(self.show_stats)
        action_bar.addWidget(export_btn)
        action_bar.addWidget(stats_btn)
        action_bar.addStretch()
        lay.addLayout(action_bar)

        # Initial plot
        self.plot()
        
    def resource_path(self, relative_path):
        """兼容 PyInstaller 打包后的资源路径"""
        if hasattr(sys, '_MEIPASS'):
            return os.path.join(sys._MEIPASS, relative_path)
        return os.path.join(os.path.abspath("."), relative_path)

    def remove_self(self):
        if self.remove_callback:
            self.remove_callback(self)
            
    def open_large_plot(self, event=None):
        xcol = self.xbox.currentText()
        ycol = self.ybox.currentText()
        x_data = self.df[xcol]
        y_data = self.df[ycol]

        # Make sure x and y are always numbers for matplotlib
        try:
            x = pd.to_numeric(x_data, errors='coerce')
            if x.isnull().all():
                raise Exception
        except Exception:
            # Try to parse as datetime, or fallback to index
            try:
                x = pd.to_datetime(x_data)
            except Exception:
                x = np.arange(len(x_data))

        y = pd.to_numeric(y_data, errors='coerce')
        dlg = MPLPlotDialog(x, y, xlabel=xcol, ylabel=ycol, title="Detailed Plot", parent=self)
        dlg.exec()

    def plot(self):
        x = self.xbox.currentText()
        y = self.ybox.currentText()
        if x not in self.df.columns or y not in self.df.columns:
            self.preview.setText("Invalid selection.")
            return

        # Professional small plot with axes, ticks, labels
        fig, ax = plt.subplots(figsize=(3.3, 1.6), dpi=100)
        fig.patch.set_alpha(0)
        ax.plot(self.df[x].head(300), self.df[y].head(300), color="#40B7FF", linewidth=2.0, alpha=0.98)

        # Axis labels (shortened for space)
        ax.set_xlabel(x, fontsize=9, color="#bbc")
        ax.set_ylabel(y, fontsize=9, color="#bbc")
        # Show ticks, but make them small and subtle
        ax.tick_params(axis='both', which='both', labelsize=8, colors="#888")
        ax.grid(True, linestyle=":", linewidth=0.6, color="#B8DBF6", alpha=0.28)
        # Remove only top/right spines for modern look
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        # Set margins for breathing room
        ax.margins(0.08)

        plt.tight_layout(pad=0.25, rect=[0, 0, 1, 1])
        buf = BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', transparent=True, pad_inches=0)
        plt.close(fig)
        buf.seek(0)
        image = QImage.fromData(buf.getvalue())
        pixmap = QPixmap.fromImage(image)
        self.preview.setPixmap(pixmap)

    def export_plot(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export plot", "plot.png", "PNG (*.png)")
        if not path:
            return
        x, y = self.xbox.currentText(), self.ybox.currentText()
        fig, ax = plt.subplots()
        try:
            ax.plot(self.df[x], self.df[y])
            ax.set(xlabel=x, ylabel=y)
            fig.savefig(path, dpi=200, bbox_inches="tight", format="png")
        except (OSError, ValueError, TypeError) as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
        finally:
            plt.close(fig)

    def show_stats(self):
        x = self.xbox.currentText()
        y = self.ybox.currentText()
        msg = f"<b>{x} stats:</b><br>{self.df[x].describe().to_string()}<br><br>"
        msg += f"<b>{y} stats:</b><br>{self.df[y].describe().to_string()}"
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self, "Stats", msg.replace("\n", "<br>"))
