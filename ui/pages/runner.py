import sys
import serial.tools.list_ports
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit, QPushButton,
    QLabel, QSpinBox, QTextEdit, QFileDialog, QApplication, QMessageBox
)
from PySide6.QtCore import Qt, QThread, Signal
import time
import os

class ProtocolWorker(QThread):
    log = Signal(str)
    progress = Signal(str)
    finished = Signal(bool)

    def __init__(self, port, method_path, repeat, delay_round, delay_scan):
        super().__init__()
        self.port = port
        self.method_path = method_path
        self.repeat = repeat
        self.delay_round = delay_round
        self.delay_scan = delay_scan
        self._running = True
        

    def run(self):
        try:
            # Dummy protocol: replace with your actual logic
            self.log.emit(f"Opening port: {self.port}")
            time.sleep(0.5)
            self.log.emit(f"Using method: {os.path.basename(self.method_path)}")
            for r in range(1, self.repeat + 1):
                if not self._running:
                    self.log.emit("Protocol cancelled.")
                    self.finished.emit(False)
                    return
                self.progress.emit(f"Round {r} / {self.repeat}")
                self.log.emit(f"--- Round {r} ---")
                for cmd in range(1, 5):
                    self.log.emit(f"  • Sending cmd {cmd}...")
                    time.sleep(self.delay_scan)
                    self.log.emit(f"  • Got data for cmd {cmd}.")
                self.log.emit(f"Sleeping {self.delay_round}s before next round.")
                if r < self.repeat:
                    time.sleep(self.delay_round)
            self.log.emit("Protocol done!")
            self.finished.emit(True)
        except Exception as e:
            self.log.emit(f"Error: {e}")
            self.finished.emit(False)

    def stop(self):
        self._running = False

class ProtocolRunnerPage(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.refresh_ports()
        self.worker = None
        self.setStyleSheet("""
            QWidget {
                background: #181828;
                color: #eee;
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 15px;
            }
            QLabel {
                color: #bbc;
                font-size: 15px;
            }
            QComboBox {
                background: #292942;
                color: #eee;
                border-radius: 8px;
                padding: 6px 16px;
                font-size: 14px;
                border: 1px solid #38385A;
                min-width: 160px;
            }
            QComboBox QAbstractItemView {
                background: #232338;
                color: #eee;
                selection-background-color: #353556;
                selection-color: #FFB14C;
                border-radius: 7px;
            }
            QLineEdit {
                background: #222233;
                color: #fff;
                border-radius: 8px;
                border: 1px solid #333350;
                padding: 6px 12px;
                font-size: 14px;
            }
            QSpinBox {
                background: #232338;
                color: #eee;
                border-radius: 8px;
                border: 1px solid #38385A;
                padding: 6px 10px;
                font-size: 14px;
                min-width: 60px;
            }
            QPushButton {
                background: #353556;
                color: #fff;
                border-radius: 9px;
                font-weight: 600;
                font-size: 15px;
                padding: 7px 22px;
                min-width: 92px;
            }
            QPushButton:disabled {
                background: #232338;
                color: #888;
            }
            QPushButton:hover {
                background: #555576;
                color: #FFB14C;
            }
            QTextEdit {
                background: #222233;
                border-radius: 12px;
                border: 1px solid #32324A;
                color: #f2f2f2;
                font-size: 14px;
                padding: 10px;
            }
        """)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(18)
        layout.setContentsMargins(24, 20, 24, 20)

        # Top: Port selection
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("COM Port:"))
        self.port_combo = QComboBox()
        port_row.addWidget(self.port_combo, 1)
        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(32)
        refresh_btn.clicked.connect(self.refresh_ports)
        port_row.addWidget(refresh_btn)
        layout.addLayout(port_row)

        # Method file
        method_row = QHBoxLayout()
        self.method_line = QLineEdit()
        self.method_line.setPlaceholderText("Select .psmethod file...")
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self.select_method_file)
        method_row.addWidget(QLabel("psmethod:"))
        method_row.addWidget(self.method_line, 1)
        method_row.addWidget(browse_btn)
        layout.addLayout(method_row)

        # Params
        params_row = QHBoxLayout()
        self.repeat_spin = QSpinBox(); self.repeat_spin.setRange(1, 9999)
        self.delay_rounds_spin = QSpinBox(); self.delay_rounds_spin.setRange(0, 9999)
        self.delay_scans_spin = QSpinBox(); self.delay_scans_spin.setRange(0, 9999)
        params_row.addWidget(QLabel("Repeats:")); params_row.addWidget(self.repeat_spin)
        params_row.addWidget(QLabel("Delay Round (s):")); params_row.addWidget(self.delay_rounds_spin)
        params_row.addWidget(QLabel("Delay Scan (s):")); params_row.addWidget(self.delay_scans_spin)
        layout.addLayout(params_row)

        # Start button and progress
        row2 = QHBoxLayout()
        self.start_btn = QPushButton("Start Protocol")
        self.start_btn.clicked.connect(self.start_protocol)
        row2.addWidget(self.start_btn)
        self.progress_label = QLabel("Status: Ready")
        row2.addWidget(self.progress_label, 1)
        layout.addLayout(row2)

        # Log/console area
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(120)
        layout.addWidget(self.log_box, 2)

    def refresh_ports(self):
        self.port_combo.clear()
        ports = list(serial.tools.list_ports.comports())
        for port in ports:
            label = f"{port.device} - {port.description}"
            self.port_combo.addItem(label, port.device)
        if self.port_combo.count() == 0:
            self.port_combo.addItem("(No COM port found)", "")

    def select_method_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Method File", "", "Method files (*.psmethod)")
        if path:
            self.method_line.setText(path)

    def start_protocol(self):
        port = self.port_combo.currentData()
        method = self.method_line.text().strip()
        repeat = self.repeat_spin.value()
        dround = self.delay_rounds_spin.value()
        dscan = self.delay_scans_spin.value()
        if not port:
            QMessageBox.warning(self, "Error", "No COM port selected.")
            return
        if not os.path.isfile(method):
            QMessageBox.warning(self, "Error", "No method file selected.")
            return
        self.log_box.clear()
        self.progress_label.setText("Status: Running…")
        self.start_btn.setEnabled(False)
        self.worker = ProtocolWorker(port, method, repeat, dround, dscan)
        self.worker.log.connect(self.log_box.append)
        self.worker.progress.connect(self.progress_label.setText)
        self.worker.finished.connect(self.protocol_done)
        self.worker.start()

    def protocol_done(self, ok):
        self.progress_label.setText("Status: Done!" if ok else "Status: Cancelled/Error")
        self.start_btn.setEnabled(True)

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        event.accept()