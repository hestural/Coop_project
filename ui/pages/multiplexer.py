import serial
import re
import serial.tools.list_ports
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QComboBox, QTextEdit, QSizePolicy
)
from PySide6.QtCore import QThread, Signal, Qt

def detect_device_name(port_info):
    manufacturer = (port_info.manufacturer or "").lower()
    description = port_info.description or ""
    if "wch" in manufacturer:
        return "Arduino Nano"
    elif "ftdi" in manufacturer:
        return "PalmSens EmStat Pico"
    elif "silicon" in manufacturer:
        return "CP210x USB to UART"
    else:
        return description or "Unknown Device"

class SerialReader(QThread):
    data_received = Signal(str)
    failed = Signal(str)

    def __init__(self, ser):
        super().__init__()
        self.ser = ser
        self.running = True

    def run(self):
        try:
            while self.running and self.ser.is_open:
                data = self.ser.readline()
                if data:
                    self.data_received.emit(data.decode(errors="replace").strip())
        except OSError as exc:
            self.failed.emit(str(exc))

    def stop(self):
        self.running = False
        self.wait()

class SerialMonitorPage(QWidget):
    block_changed = Signal(int)

    def __init__(self):
        super().__init__()
        self.ser = None
        self.reader_thread = None
        self.init_ui()
        self.setStyleSheet("""
            QWidget {
                background: #1B1B28;
                color: #eee;
                font-family: 'Segoe UI', 'Arial';
                font-size: 15px;
            }
            QLabel {
                color: #bbc;
                font-size: 15px;
            }
            QComboBox {
                background: #292942;
                color: #fff;
                border-radius: 7px;
                padding: 4px 12px;
                font-size: 14px;
                border: 1px solid #38385A;
                min-width: 170px;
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
                font-weight: bold;
                font-size: 15px;
                padding: 6px 16px;
                min-width: 82px;
            }
            QPushButton:disabled {
                background: #232338;
                color: #888;
            }
            QPushButton:hover {
                background: #444466;
                color: #FFB14C;
            }
            QTextEdit {
                background: #232338;
                border-radius: 10px;
                border: 1px solid #2c2c3a;
                color: #eee;
                font-size: 14px;
                padding: 8px;
            }
            QLabel {
                background-color: transparent;
            }
        """)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(18)
        layout.setContentsMargins(28, 24, 28, 24)

        # Title
        title = QLabel("Serial Block Controller")
        title.setStyleSheet("font-size: 21px; color: #FFB14C; font-weight: bold; background-color: transparent")
        layout.addWidget(title, alignment=Qt.AlignLeft)

        # COM port row
        port_row = QHBoxLayout()
        port_row.setSpacing(12)
        port_row.addWidget(QLabel("Port:"))
        self.port_combo = QComboBox()
        self.port_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.refresh_ports()
        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(36)
        refresh_btn.setToolTip("Refresh port list")
        refresh_btn.clicked.connect(self.refresh_ports)
        port_row.addWidget(self.port_combo, 2)
        port_row.addWidget(refresh_btn)
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.clicked.connect(self.connect_serial)
        port_row.addWidget(self.connect_btn)
        layout.addLayout(port_row)

        # Block buttons row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)
        self.block_btns = []
        for i in range(1, 5):
            btn = QPushButton(f"Block {i}")
            btn.clicked.connect(lambda _, x=i: self.send_block(x))
            btn.setEnabled(False)
            self.block_btns.append(btn)
            btn_row.addWidget(btn)
        layout.addLayout(btn_row)

        # Serial monitor
        layout.addWidget(QLabel("Serial Monitor:"))
        self.textbox = QTextEdit()
        self.textbox.setReadOnly(True)
        self.textbox.setMinimumHeight(150)
        layout.addWidget(self.textbox, 2)

    def refresh_ports(self):
        self.port_combo.clear()
        self.port_map = {}
        ports = serial.tools.list_ports.comports()
        for port in ports:
            name = detect_device_name(port)
            label = f"{port.device} - {name}"
            self.port_combo.addItem(label)
            self.port_map[label] = port.device

    def connect_serial(self):
        label = self.port_combo.currentText()
        port = self.port_map.get(label)
        if not port:
            self.textbox.append("⚠️ No COM port selected.")
            return
        try:
            self.ser = serial.Serial(port, 9600, timeout=0.25, write_timeout=1)
            self.textbox.append(f"✅ Connected to {port}")
            self.connect_btn.setText("Disconnect")
            self.connect_btn.clicked.disconnect()
            self.connect_btn.clicked.connect(self.disconnect_serial)
            for b in self.block_btns:
                b.setEnabled(True)
            self.reader_thread = SerialReader(self.ser)
            self.reader_thread.data_received.connect(self.update_textbox)
            self.reader_thread.failed.connect(self.serial_error)
            self.reader_thread.start()
        except Exception as e:
            self.textbox.append(f"❌ Failed to connect: {e}")

    def serial_error(self, error):
        if self.sender() is self.reader_thread:
            self.textbox.append(f"Serial error: {error}")
            self.disconnect_serial()

    def disconnect_serial(self):
        if self.reader_thread:
            self.reader_thread.stop()
            self.reader_thread = None
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.ser = None
        self.connect_btn.setText("Connect")
        self.connect_btn.clicked.disconnect()
        self.connect_btn.clicked.connect(self.connect_serial)
        for b in self.block_btns:
            b.setEnabled(False)
        self.textbox.append("🔌 Disconnected.")

    def send_block(self, number):
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(f"{number}\n".encode())
            except OSError as exc:
                self.textbox.append(f"Serial error: {exc}")
                self.disconnect_serial()
                return
            self.textbox.append(f"> Sent: {number}")
        else:
            self.textbox.append("⚠️ Serial port not connected.")

    def update_textbox(self, data):
        self.textbox.append(f"< Received: {data}")
        match = re.fullmatch(r"Received\s+(?:block\s+)?(\d+)", data, re.I)
        if match:
            self.block_changed.emit(int(match[1]))

    def closeEvent(self, event):
        if self.reader_thread:
            self.reader_thread.stop()
        if self.ser and self.ser.is_open:
            self.ser.close()
        event.accept()
