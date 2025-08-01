import sys
import serial.tools.list_ports
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLineEdit, QPushButton,
    QLabel, QSpinBox, QTextEdit, QFileDialog, QApplication, QMessageBox, QCheckBox
)
from PySide6.QtCore import Qt, QThread, Signal
import os, math, serial, os, csv, time, asyncio
from pspython import pspymethods, pspyfiles, pspyinstruments

class ProtocolWorker(QThread):
    log = Signal(str)
    progress = Signal(str)
    finished = Signal(bool)

    def __init__(self, port, method_path, repeat, delay_round, delay_scan, use_hardsync):
        super().__init__()
        self.port = port
        self.method_path = method_path
        self.repeat = repeat
        self.delay_round = delay_round
        self.delay_scan = delay_scan
        self._running = True
        self.use_hardsync = use_hardsync

    def stop(self):
        self._running = False

    def run(self):
        async def async_protocol():
            def ensure_dir(path):
                if not os.path.exists(path):
                    os.makedirs(path, exist_ok=True)
                return path

            def open_writer(path, header):
                f = open(path, "a", newline="")
                if f.tell() == 0:
                    csv.writer(f).writerow(header)
                return f, csv.writer(f)

            async def setup_instruments(cb_factory):
                instruments = await pspyinstruments.discover_instruments_async()
                self.log.emit(f"🔍 Found {len(instruments)} instrument(s).")
                managers = {}
                for idx, inst in enumerate(instruments, start=1):
                    m = pspyinstruments.InstrumentManagerAsync(
                        new_data_callback=cb_factory(idx)
                    )
                    ok = await m.connect(inst)
                    if not ok:
                        raise RuntimeError(f"❌ Cannot connect to instrument {idx}")
                    managers[idx] = m
                    self.log.emit(f"✅ Connected instrument {idx}: {inst.name}")
                return managers

            async def run_one_synchronized_measurement(managers, method):
                main_id = 1
                followers = [m for cid, m in managers.items() if cid != main_id]
                init_tasks, meas_tasks = [], []
                for m in followers:
                    init_t, res_t = m.initiate_hardware_sync_follower_channel(method)
                    init_tasks.append(init_t)
                    meas_tasks.append(res_t)
                await asyncio.gather(*init_tasks)
                meas_tasks.append(managers[main_id].measure(method))
                return await asyncio.gather(*meas_tasks)

            buffer = {}
            self.log.emit(f"📦 Attempting to open serial port: {self.port}")
            try:
                ser = serial.Serial(self.port, 9600, timeout=1)
                self.log.emit("✅ Serial port opened successfully.")
            except Exception as e:
                self.log.emit(f"❌ Failed to open serial port: {e}")
                raise
            time.sleep(2)

            out_dir = os.path.join(os.path.dirname(self.method_path), "round_files")
            base_dir = ensure_dir(out_dir)
            method = pspyfiles.load_method_file(self.method_path)
            method.use_hardware_sync = self.use_hardsync
            # method.use_hardware_sync = True
            method_name = os.path.splitext(os.path.basename(self.method_path))[0]

            file_cache = {}
            current_round, current_cmd = 0, 0

            def writer_for(channel):
                key = (current_round, channel)
                if key not in file_cache:
                    fname = os.path.join(base_dir, f"{method_name}_round{current_round}_chan{channel}.csv")
                    f, w = open_writer(fname, header=["command", "point_index", "x", "y"])
                    file_cache[key] = (f, w)
                return file_cache[key][1]

            def cb_factory(channel):
                def _cb(new_data):
                    round_buf = buffer.setdefault(current_round, {}) \
                        .setdefault(channel, {}) \
                        .setdefault(current_cmd, [])
                    for pt in new_data:
                        round_buf.append((
                            pt.get("index"),
                            pt.get("x"),
                            pt.get("y"),
                        ))
                return _cb

            managers = await setup_instruments(cb_factory)

            for r in range(1, self.repeat + 1):
                if not self._running:
                    self.log.emit("Protocol cancelled.")
                    self.finished.emit(False)
                    return

                current_round = r
                self.progress.emit(f"Round {r} / {self.repeat}")
                self.log.emit(f"\n▶ Round {r}/{self.repeat}")

                for cmd in (1, 2, 3, 4):
                    if not self._running:
                        self.log.emit("Protocol cancelled.")
                        self.finished.emit(False)
                        return

                    current_cmd = cmd
                    self.log.emit(f"📡 Send '{cmd}' to serial")
                    ser.write(str(cmd).encode())
                    time.sleep(self.delay_scan + 1)

                    try:
                        await run_one_synchronized_measurement(managers, method)
                        self.log.emit(f"  • Got data for cmd {cmd}.")
                    except Exception as e:
                        self.log.emit(f"❌ Measurement error: {e}")

                for channel, cmd_dict in buffer.pop(current_round, {}).items():
                    rows = {}
                    for cmd_id, points in cmd_dict.items():
                        for idx, x, y in points:
                            row = rows.setdefault(idx, {"point_index": idx})
                            row[f"cmd{cmd_id}_x"] = x
                            row[f"cmd{cmd_id}_y"] = y
                    ordered_cols = ["point_index"] + [
                        f"cmd{c}_{xy}"
                        for c in (1, 2, 3, 4)
                        for xy in ("x", "y")
                    ]
                    rows_list = [rows[k] for k in sorted(rows)]
                    for row in rows_list:
                        for col in ordered_cols:
                            row.setdefault(col, "")
                    fname = os.path.join(
                        base_dir, f"{method_name}_round{current_round}_chan{channel}.csv"
                    )
                    with open(fname, "w", newline="") as f:
                        w = csv.DictWriter(f, fieldnames=ordered_cols)
                        w.writeheader()
                        w.writerows(rows_list)
                    self.log.emit(f"📂 saved {fname}")

                if r < self.repeat:
                    self.log.emit(f"⏳ Wait {self.delay_round}s before next round …")
                    time.sleep(self.delay_round)

            for (f, _) in file_cache.values():
                f.close()
            ser.close()
            await asyncio.gather(*[m.disconnect() for m in managers.values()])
            self.log.emit("🏎 All rounds done.")
            self.finished.emit(True)

        try:
            asyncio.run(async_protocol())
        except Exception as e:
            self.log.emit(f"Error: {e}")
            self.finished.emit(False)
            
class ProtocolRunnerPage(QWidget):
    def __init__(self):
        super().__init__()
        self.init_ui()
        self.refresh_ports()
        self.worker = None
        self.method_paths = []
        self.current_method_index = 0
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
                background-color: transparent;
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
            QCheckBox {
                background-color: transparent;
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

        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("COM Port:"))
        self.port_combo = QComboBox()
        port_row.addWidget(self.port_combo, 1)
        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(32)
        refresh_btn.clicked.connect(self.refresh_ports)
        port_row.addWidget(refresh_btn)
        layout.addLayout(port_row)

        method_row = QHBoxLayout()
        self.method_line = QLabel("No method files selected.")
        self.method_line.setWordWrap(True)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self.select_method_file)
        method_row.addWidget(QLabel("psmethod:"))
        method_row.addWidget(self.method_line, 1)
        method_row.addWidget(browse_btn)
        layout.addLayout(method_row)

        params_row = QHBoxLayout()
        self.repeat_spin = QSpinBox(); self.repeat_spin.setRange(1, 9999)
        self.delay_rounds_spin = QSpinBox(); self.delay_rounds_spin.setRange(0, 9999)
        self.delay_scans_spin = QSpinBox(); self.delay_scans_spin.setRange(0, 9999)
        self.hardsync_check = QCheckBox()
        self.hardsync_check.setChecked(True)
        params_row.addWidget(QLabel("Repeats:")); params_row.addWidget(self.repeat_spin)
        params_row.addWidget(QLabel("Delay Round (s):")); params_row.addWidget(self.delay_rounds_spin)
        params_row.addWidget(QLabel("Delay Scan (s):")); params_row.addWidget(self.delay_scans_spin)
        params_row.addWidget(QLabel("Hardware Sync: ")); params_row.addWidget(self.hardsync_check)
        layout.addLayout(params_row)

        row2 = QHBoxLayout()
        self.start_btn = QPushButton("Start Protocol")
        self.start_btn.clicked.connect(self.start_protocol)
        row2.addWidget(self.start_btn)
        self.progress_label = QLabel("Status: Ready")
        row2.addWidget(self.progress_label, 1)
        layout.addLayout(row2)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(120)
        layout.addWidget(self.log_box, 2)

        self.estimate_label = QLabel("Estimated Time: --")
        layout.addWidget(self.estimate_label)
        self.repeat_spin.valueChanged.connect(self.update_estimate)
        self.delay_rounds_spin.valueChanged.connect(self.update_estimate)
        self.delay_scans_spin.valueChanged.connect(self.update_estimate)

    def detect_device_name(self, port_info):
        manu = (port_info.manufacturer or "").lower()
        if "wch" in manu:
            return "Arduino Nano"
        elif "ftdi" in manu:
            return "PalmSens EmStat Pico"
        else:
            return port_info.description or "Unknown Device"

    def update_estimate(self):
        try:
            repeat = self.repeat_spin.value()
            dround = self.delay_rounds_spin.value()
            dscan = self.delay_scans_spin.value()
            total_time = 0
            for path in self.method_paths:
                if os.path.isfile(path):
                    method = pspyfiles.load_method_file(path)
                    est = math.ceil(pspymethods.get_method_estimated_duration(method))
                    total_time += est
            totaltimeins = ((3 * dscan) + (4 * total_time) + (repeat * dround))
            totaltimeinm = round(totaltimeins / 60, 2)
            totaltimeinh = round(totaltimeins / 3600, 3)
            self.estimate_label.setText(
                f"Estimated Time: {totaltimeins}s / {totaltimeinm}min / {totaltimeinh}h"
            )
        except Exception:
            self.estimate_label.setText("Estimated Time: Failed")

    def refresh_ports(self):
        self.port_combo.clear()
        ports = list(serial.tools.list_ports.comports())
        for port in ports:
            label = f"{port.device} - {self.detect_device_name(port)}"
            self.port_combo.addItem(label, port.device)
        if self.port_combo.count() == 0:
            self.port_combo.addItem("(No COM port found)", "")

    def select_method_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Method File", "", "Method files (*.psmethod)")
        if path:
            if path not in self.method_paths:
                self.method_paths.append(path)
            display_names = [os.path.basename(str(p)) for p in self.method_paths]
            self.method_line.setText(" | ".join(display_names))
            self.update_estimate()

    def start_protocol(self):
        if not self.method_paths:
            QMessageBox.warning(self, "Warning", "No method files selected.")
            return
        port = self.port_combo.currentData()
        if not port:
            QMessageBox.warning(self, "Error", "No COM port selected.")
            return

        self.log_box.clear()
        self.progress_label.setText("Status: Running…")
        self.start_btn.setEnabled(False)

        # Setup round and method tracking
        self.total_rounds = self.repeat_spin.value()
        self.current_round = 1
        self.current_method_index = 0

        self.run_next_method_in_round()

    # This method is replaced by run_next_method_in_round
    def run_next_method(self):
        if self.current_method_index >= len(self.method_paths):
            self.progress_label.setText("Status: All Done!")
            self.start_btn.setEnabled(True)
            return

        port = self.port_combo.currentData()
        repeat = self.repeat_spin.value()
        dround = self.delay_rounds_spin.value()
        dscan = self.delay_scans_spin.value()
        hsync = self.hardsync_check.isChecked()
        method_path = self.method_paths[self.current_method_index]
        self.current_method_index += 1
        self.log_box.append(f"\n=== Running: {os.path.basename(method_path)} ===")

        self.worker = ProtocolWorker(port, method_path, repeat, dround, dscan, hsync)
        self.worker.log.connect(self.log_box.append)
        self.worker.progress.connect(self.progress_label.setText)
        self.worker.finished.connect(lambda ok: self.run_next_method())
        self.worker.start()
        
    def run_next_method_in_round(self):
        if self.current_method_index >= len(self.method_paths):
            self.current_method_index = 0
            self.current_round += 1

            if self.current_round > self.total_rounds:
                self.progress_label.setText("Status: All Done!")
                self.start_btn.setEnabled(True)
                return

        method_path = self.method_paths[self.current_method_index]
        self.current_method_index += 1

        port = self.port_combo.currentData()
        dround = self.delay_rounds_spin.value()
        dscan = self.delay_scans_spin.value()
        hsync = self.hardsync_check.isChecked()
        repeat = 1  # we manually handle repeats round-by-round

        self.log_box.append(f"\n▶ Round {self.current_round}/{self.total_rounds} — Running: {os.path.basename(method_path)}")

        self.worker = ProtocolWorker(port, method_path, repeat, dround, dscan, hsync)
        self.worker.log.connect(self.log_box.append)
        self.worker.progress.connect(self.progress_label.setText)
        self.worker.finished.connect(lambda ok: self.run_next_method_in_round())
        self.worker.start()


    def protocol_done(self, ok):
        self.progress_label.setText("Status: Done!" if ok else "Status: Cancelled/Error")
        self.start_btn.setEnabled(True)

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        event.accept()
