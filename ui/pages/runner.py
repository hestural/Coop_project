import asyncio
import itertools
import math
import os
import sys
from core.records import APP_VERSION, Run, by_channel, now

import serial
import serial.tools.list_ports
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QComboBox,
    QSpinBox,
)

import pypalmsens as ps


def parse_number_list(text: str, cast=float):
    if not text.strip():
        return []
    parts = []
    for chunk in text.replace("\n", ",").replace(" ", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts.append(cast(chunk))
    return parts


def detect_device_name(port_info):
    manu = (port_info.manufacturer or "").lower()
    desc = port_info.description or ""
    if "wch" in manu:
        return "Arduino Nano"
    if "ftdi" in manu:
        return "PalmSens EmStat Pico"
    if "silicon" in manu:
        return "CP210x USB-UART"
    return desc or "Unknown Device"


def list_serial_ports():
    ports = serial.tools.list_ports.comports()
    items = []
    for port in ports:
        label = f"{port.device} - {detect_device_name(port)}"
        items.append((label, port.device))
    return items


def build_amplitudes_from_range(min_mv: float, max_mv: float, step_mv: float):
    if not all(math.isfinite(v) and v > 0 for v in (min_mv, max_mv, step_mv)) or max_mv < min_mv:
        raise ValueError("Use positive finite amplitudes and step, with max >= min.")
    count = math.floor((max_mv - min_mv) / step_mv + 1e-9) + 1
    if count > 10000:
        raise ValueError("Too many amplitude steps.")
    return [round(min_mv + i * step_mv, 9) / 1000 for i in range(count)]


def build_swv_method(
    freq_hz: float,
    amp_v: float,
    current_range_max: str,
    current_range_min: str,
    current_range_start: str,
    conditioning_potential: float,
    conditioning_time: float,
    begin_potential: float,
    end_potential: float,
    step_potential: float,
    use_hardsync: bool,
):
    method = ps.SquareWaveVoltammetry(
        current_range={
            "max": current_range_max,
            "min": current_range_min,
            "start": current_range_start,
        },
        pretreatment={
            "conditioning_potential": float(conditioning_potential),
            "conditioning_time": float(conditioning_time),
        },
        begin_potential=float(begin_potential),
        end_potential=float(end_potential),
        step_potential=float(step_potential),
        amplitude=float(amp_v),
        frequency=float(freq_hz),
    )
    method.general.use_hardware_sync = bool(use_hardsync)
    return method


class ProtocolWorker(QThread):
    log = Signal(str)
    progress = Signal(str)
    block_changed = Signal(int)

    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self._running = True

    def stop(self):
        self._running = False

    async def pause(self, seconds):
        deadline = asyncio.get_running_loop().time() + seconds
        while self._running:
            left = deadline - asyncio.get_running_loop().time()
            if left <= 0:
                break
            await asyncio.sleep(min(left, 0.1))

    def run(self):
        self.success = False
        record = None
        try:
            record = Run(self.cfg, ps.__version__)
            self.log.emit(f"Run folder: {record.path}")
            asyncio.run(self.async_protocol(record))
            if self._running and record.info["saved"] != record.info["expected"]:
                raise RuntimeError("Incomplete measurement set")
            record.update(status="complete" if self._running else "cancelled", ended=now())
            self.success = self._running
            self.log.emit("All rounds finished." if self.success else "Stopped.")
        except Exception as exc:
            self.log.emit(f"Error: {exc}")
            if record:
                try:
                    record.update(status="failed", error=str(exc), ended=now())
                except OSError as err:
                    self.log.emit(f"Cannot update run status: {err}")

    async def async_protocol(self, record):
        cfg = self.cfg
        freqs = cfg["freqs"]
        amps = cfg["amps"]
        wait_time = cfg["wait_time"]
        rounds = cfg["rounds"]
        channels = cfg["channels"]
        switcher_enabled = cfg["block_switch_enabled"]
        switcher_port = cfg["block_switch_port"]
        block_settle_time = cfg["block_settle_time"]
        blocks_total = cfg["blocks_total"]
        repeats_per_combo = cfg["repeats_per_combo"]

        ser = None
        try:
            if switcher_enabled:
                if not switcher_port:
                    raise ValueError("Block switcher enabled but no COM port selected.")
                self.log.emit(f"Connecting block switcher on {switcher_port} @ 9600...")
                ser = serial.Serial(switcher_port, 9600, timeout=1, write_timeout=2)
                await self.pause(2.0)
                self.log.emit("Block switcher connected.")

            if not self._running:
                return
            self.log.emit("Discovering PalmSens instruments...")
            instruments = await ps.discover_async()
            self.log.emit(f"Discovered {len(instruments)} instrument(s).")
            if not instruments:
                raise RuntimeError("No PalmSens instruments discovered.")

            devices = by_channel(instruments, channels)
            if len({i.name for i in instruments}) != 1:
                raise ValueError("Select a single multichannel instrument.")
            record.update(instruments={ch: devices[ch].id for ch in channels})
            if not self._running:
                return
            total_combos = rounds * blocks_total * len(freqs) * len(amps) * repeats_per_combo
            combo_counter = 0

            async with ps.InstrumentPoolAsync(instruments) as pool:
                for round_idx in range(1, rounds + 1):
                    if not self._running:
                        self.log.emit("Protocol cancelled.")
                        return

                    self.log.emit(f"\n▶ Starting round {round_idx}/{rounds}")
                    self.progress.emit(f"Round {round_idx}/{rounds}")

                    for block in range(1, blocks_total + 1):
                        if not self._running:
                            self.log.emit("Protocol cancelled.")
                            return

                        if switcher_enabled and ser is not None:
                            msg = f"{block}\n"
                            self.log.emit(f"Switching to block {block}...")
                            ser.write(msg.encode("utf-8"))
                            self.log.emit(f"Sent {block} to switcher. Waiting {block_settle_time:.1f}s...")
                            await self.pause(block_settle_time)
                        else:
                            self.log.emit(f"(No switcher) Starting block {block}...")

                        self.block_changed.emit(block)

                        for freq_hz, amp_v in itertools.product(freqs, amps):
                            for repeat_idx in range(1, repeats_per_combo + 1):
                                if not self._running:
                                    self.log.emit("Protocol cancelled.")
                                    return

                                combo_counter += 1
                                self.progress.emit(
                                    f"Round {round_idx}/{rounds} | Block {block}/{blocks_total} | "
                                    f"Combo {combo_counter}/{total_combos}"
                                )
                                self.log.emit(
                                    f"[Round {round_idx}][Block {block}] Running freq={freq_hz} Hz, "
                                    f"amp={amp_v} V, repeat {repeat_idx}/{repeats_per_combo}"
                                )

                                method = build_swv_method(
                                    freq_hz=freq_hz,
                                    amp_v=amp_v,
                                    current_range_max=cfg["cr_max"],
                                    current_range_min=cfg["cr_min"],
                                    current_range_start=cfg["cr_start"],
                                    conditioning_potential=cfg["cond_potential"],
                                    conditioning_time=cfg["cond_time"],
                                    begin_potential=cfg["begin_potential"],
                                    end_potential=cfg["end_potential"],
                                    step_potential=cfg["step_potential"],
                                    use_hardsync=cfg["use_hardsync"],
                                )

                                measurements = await pool.measure(method)
                                results = by_channel(measurements, channels)
                                # Finish saving an acquired batch even after Stop.
                                for ch in channels:
                                    record.save(results[ch], ch, round_idx, block, freq_hz, amp_v,
                                                repeat_idx, ps.save_session_file)

                                self.log.emit(
                                    f"[Round {round_idx}][Block {block}] Done freq={freq_hz} Hz, amp={amp_v} V"
                                )
                                if wait_time > 0:
                                    await self.pause(wait_time)

                    delay_round = cfg["delay_round"]
                    if round_idx < rounds and delay_round > 0 and self._running:
                        self.log.emit(f"Waiting {delay_round}s before next round...")
                        await self.pause(delay_round)


        finally:
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass


class ProtocolRunnerPage(QWidget):
    block_changed = Signal(int)

    def __init__(self):
        super().__init__()
        self.worker = None
        self.port_label_to_device = {}
        self.init_ui()
        self.refresh_ports()
        self.setStyleSheet(
            """
            QWidget {
                background: #181828;
                color: #eee;
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 14px;
            }
            QLabel {
                color: #bbc;
                background-color: transparent;
            }
            QComboBox, QLineEdit, QSpinBox {
                background: #232338;
                color: #eee;
                border-radius: 8px;
                border: 1px solid #38385A;
                padding: 6px 10px;
            }
            QComboBox QAbstractItemView {
                background: #232338;
                color: #eee;
                selection-background-color: #353556;
                selection-color: #FFB14C;
            }
            QPushButton {
                background: #353556;
                color: #fff;
                border-radius: 9px;
                font-weight: 600;
                padding: 7px 18px;
            }
            QPushButton:hover {
                background: #555576;
                color: #FFB14C;
            }
            QPushButton:disabled {
                background: #232338;
                color: #888;
            }
            QTextEdit {
                background: #222233;
                border-radius: 12px;
                border: 1px solid #32324A;
                color: #f2f2f2;
                padding: 10px;
            }
            QGroupBox {
                border: 1px solid #32324A;
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 6px 0 6px;
            }
            """
        )

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(14)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel(f"ElectroLab Suite — PalmSens SWV Runner {APP_VERSION}")
        layout.addWidget(title)

        out_row = QHBoxLayout()
        out_row.addWidget(QLabel("Output Folder:"))
        self.base_dir_line = QLineEdit()
        out_row.addWidget(self.base_dir_line, 1)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self.select_output_dir)
        out_row.addWidget(browse_btn)
        layout.addLayout(out_row)

        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Switcher COM Port:"))
        self.port_combo = QComboBox()
        port_row.addWidget(self.port_combo, 1)
        refresh_btn = QPushButton("↻")
        refresh_btn.setFixedWidth(34)
        refresh_btn.clicked.connect(self.refresh_ports)
        port_row.addWidget(refresh_btn)
        self.block_switch_enabled_check = QCheckBox("Enable block switcher")
        self.block_switch_enabled_check.setChecked(True)
        port_row.addWidget(self.block_switch_enabled_check)
        layout.addLayout(port_row)

        top_grid = QGridLayout()
        top_grid.addWidget(QLabel("Frequencies (Hz):"), 0, 0)
        self.freq_list_line = QLineEdit("50,75,100,125,150,175,200,225,250,275,300")
        top_grid.addWidget(self.freq_list_line, 0, 1, 1, 5)

        top_grid.addWidget(QLabel("Amp min (mV):"), 1, 0)
        self.amp_min_line = QLineEdit("10")
        top_grid.addWidget(self.amp_min_line, 1, 1)
        top_grid.addWidget(QLabel("Amp max (mV):"), 1, 2)
        self.amp_max_line = QLineEdit("50")
        top_grid.addWidget(self.amp_max_line, 1, 3)
        top_grid.addWidget(QLabel("Amp step (mV):"), 1, 4)
        self.amp_step_line = QLineEdit("5")
        top_grid.addWidget(self.amp_step_line, 1, 5)

        top_grid.addWidget(QLabel("Custom amps (V):"), 2, 0)
        self.amp_custom_line = QLineEdit("")
        top_grid.addWidget(self.amp_custom_line, 2, 1, 1, 5)

        top_grid.addWidget(QLabel("Rounds:"), 3, 0)
        self.rounds_spin = QSpinBox()
        self.rounds_spin.setRange(1, 9999)
        self.rounds_spin.setValue(1)
        top_grid.addWidget(self.rounds_spin, 3, 1)

        top_grid.addWidget(QLabel("Repeat / combo:"), 3, 2)
        self.repeats_per_combo_spin = QSpinBox()
        self.repeats_per_combo_spin.setRange(1, 9999)
        self.repeats_per_combo_spin.setValue(1)
        top_grid.addWidget(self.repeats_per_combo_spin, 3, 3)

        top_grid.addWidget(QLabel("Wait combo (s):"), 3, 4)
        self.wait_time_line = QLineEdit("2")
        top_grid.addWidget(self.wait_time_line, 3, 5)

        top_grid.addWidget(QLabel("Delay round (s):"), 4, 0)
        self.delay_round_line = QLineEdit("0")
        top_grid.addWidget(self.delay_round_line, 4, 1)

        top_grid.addWidget(QLabel("Blocks total:"), 4, 2)
        self.blocks_total_spin = QSpinBox()
        self.blocks_total_spin.setRange(1, 64)
        self.blocks_total_spin.setValue(4)
        top_grid.addWidget(self.blocks_total_spin, 4, 3)

        top_grid.addWidget(QLabel("Block settle (s):"), 4, 4)
        self.block_settle_line = QLineEdit("1")
        top_grid.addWidget(self.block_settle_line, 4, 5)

        self.is_12ch_check = QCheckBox("12-channel potentiostat mapping")
        self.is_12ch_check.setChecked(True)
        top_grid.addWidget(self.is_12ch_check, 5, 0, 1, 3)

        self.hardsync_check = QCheckBox("Hardware sync")
        self.hardsync_check.setChecked(True)
        top_grid.addWidget(self.hardsync_check, 5, 3, 1, 3)

        top_box = QGroupBox("Sweep Settings")
        top_box.setLayout(top_grid)
        layout.addWidget(top_box)

        params_grid = QGridLayout()
        params_grid.addWidget(QLabel("Current max:"), 0, 0)
        self.cr_max_line = QLineEdit("100uA")
        params_grid.addWidget(self.cr_max_line, 0, 1)
        params_grid.addWidget(QLabel("Current min:"), 0, 2)
        self.cr_min_line = QLineEdit("100nA")
        params_grid.addWidget(self.cr_min_line, 0, 3)
        params_grid.addWidget(QLabel("Current start:"), 0, 4)
        self.cr_start_line = QLineEdit("1uA")
        params_grid.addWidget(self.cr_start_line, 0, 5)

        params_grid.addWidget(QLabel("Cond potential (V):"), 1, 0)
        self.cond_potential_line = QLineEdit("-0.5")
        params_grid.addWidget(self.cond_potential_line, 1, 1)
        params_grid.addWidget(QLabel("Cond time (s):"), 1, 2)
        self.cond_time_line = QLineEdit("2")
        params_grid.addWidget(self.cond_time_line, 1, 3)

        params_grid.addWidget(QLabel("Begin potential (V):"), 2, 0)
        self.begin_potential_line = QLineEdit("-0.5")
        params_grid.addWidget(self.begin_potential_line, 2, 1)
        params_grid.addWidget(QLabel("End potential (V):"), 2, 2)
        self.end_potential_line = QLineEdit("0.5")
        params_grid.addWidget(self.end_potential_line, 2, 3)
        params_grid.addWidget(QLabel("Step potential (V):"), 2, 4)
        self.step_potential_line = QLineEdit("0.001")
        params_grid.addWidget(self.step_potential_line, 2, 5)

        params_box = QGroupBox("SWV Parameters")
        params_box.setLayout(params_grid)
        layout.addWidget(params_box)

        btn_row = QHBoxLayout()
        self.start_btn = QPushButton("Start")
        self.start_btn.clicked.connect(self.start_protocol)
        btn_row.addWidget(self.start_btn)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.clicked.connect(self.stop_protocol)
        self.stop_btn.setEnabled(False)
        btn_row.addWidget(self.stop_btn)

        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self.preview_protocol)
        btn_row.addWidget(self.preview_btn)

        self.progress_label = QLabel("Status: Ready")
        btn_row.addWidget(self.progress_label, 1)
        layout.addLayout(btn_row)

        self.estimate_label = QLabel("Estimated combos: --")
        layout.addWidget(self.estimate_label)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMinimumHeight(180)
        layout.addWidget(self.log_box, 1)

        tracked_widgets = [
            self.base_dir_line,
            self.freq_list_line,
            self.amp_min_line,
            self.amp_max_line,
            self.amp_step_line,
            self.amp_custom_line,
            self.wait_time_line,
            self.delay_round_line,
            self.block_settle_line,
            self.cr_max_line,
            self.cr_min_line,
            self.cr_start_line,
            self.cond_potential_line,
            self.cond_time_line,
            self.begin_potential_line,
            self.end_potential_line,
            self.step_potential_line,
        ]
        for widget in tracked_widgets:
            widget.textChanged.connect(self.update_estimate)
        self.block_switch_enabled_check.toggled.connect(self.update_estimate)
        self.port_combo.currentIndexChanged.connect(self.update_estimate)
        self.rounds_spin.valueChanged.connect(self.update_estimate)
        self.repeats_per_combo_spin.valueChanged.connect(self.update_estimate)
        self.blocks_total_spin.valueChanged.connect(self.update_estimate)
        self.is_12ch_check.stateChanged.connect(self.update_estimate)
        self.update_estimate()

    def append_log(self, text: str):
        self.log_box.append(text)

    def refresh_ports(self):
        self.port_combo.clear()
        self.port_label_to_device = {}
        items = list_serial_ports()
        for label, device in items:
            self.port_combo.addItem(label, device)
            self.port_label_to_device[label] = device
        if self.port_combo.count() == 0:
            self.port_combo.addItem("(No COM port found)", "")

    def select_output_dir(self):
        path = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if path:
            self.base_dir_line.setText(path)

    def collect_config(self):
        base_dir = self.base_dir_line.text().strip()
        if not base_dir:
            raise ValueError("Please select an output folder.")

        freqs = parse_number_list(self.freq_list_line.text(), cast=float)
        if not freqs:
            raise ValueError("Frequency list is empty or invalid.")

        custom_amp = self.amp_custom_line.text().strip()
        if custom_amp:
            amps = parse_number_list(custom_amp, cast=float)
            if not amps:
                raise ValueError("Custom amplitude list is invalid.")
        else:
            amps = build_amplitudes_from_range(
                float(self.amp_min_line.text()),
                float(self.amp_max_line.text()),
                float(self.amp_step_line.text()),
            )

        cfg = {
            "base_dir": base_dir,
            "freqs": freqs,
            "amps": amps,
            "rounds": self.rounds_spin.value(),
            "repeats_per_combo": self.repeats_per_combo_spin.value(),
            "wait_time": float(self.wait_time_line.text()),
            "delay_round": float(self.delay_round_line.text()),
            "blocks_total": self.blocks_total_spin.value(),
            "block_settle_time": float(self.block_settle_line.text()),
            "channels": list(range(1, 13 if self.is_12ch_check.isChecked() else 5)),
            "cr_max": self.cr_max_line.text().strip(),
            "cr_min": self.cr_min_line.text().strip(),
            "cr_start": self.cr_start_line.text().strip(),
            "cond_potential": float(self.cond_potential_line.text()),
            "cond_time": float(self.cond_time_line.text()),
            "begin_potential": float(self.begin_potential_line.text()),
            "end_potential": float(self.end_potential_line.text()),
            "step_potential": float(self.step_potential_line.text()),
            "block_switch_enabled": self.block_switch_enabled_check.isChecked(),
            "block_switch_port": self.port_combo.currentData(),
            "use_hardsync": self.hardsync_check.isChecked(),
        }

        for values in (freqs, amps):
            if len(set(values)) != len(values) or not all(math.isfinite(x) and x > 0 for x in values):
                raise ValueError("Use unique, positive, finite frequencies and amplitudes.")
        if not all(math.isfinite(x) for x in cfg.values() if isinstance(x, float)):
            raise ValueError("Parameters must be finite.")
        if cfg["step_potential"] <= 0 or cfg["cond_time"] < 0:
            raise ValueError("Use a positive potential step and nonnegative conditioning time.")
        if cfg["block_switch_enabled"] and not cfg["block_switch_port"]:
            raise ValueError("Block switcher is enabled but no valid COM port is selected.")
        if cfg["wait_time"] < 0 or cfg["delay_round"] < 0 or cfg["block_settle_time"] < 0:
            raise ValueError("Wait/delay values must be >= 0.")
        return cfg

    def update_estimate(self):
        try:
            cfg = self.collect_config()
            combos_per_round = cfg["blocks_total"] * len(cfg["freqs"]) * len(cfg["amps"]) * cfg["repeats_per_combo"]
            total_combos = combos_per_round * cfg["rounds"]
            estimated_wait_only = total_combos * cfg["wait_time"] + max(0, cfg["rounds"] - 1) * cfg["delay_round"]
            self.estimate_label.setText(
                f"Estimated combos: {total_combos} total | channels/map: {len(cfg['channels'])} | "
                f"wait-only time: {round(estimated_wait_only / 60, 2)} min"
            )
        except Exception:
            self.estimate_label.setText("Estimated combos: Failed")

    def preview_protocol(self):
        try:
            cfg = self.collect_config()
            combos = itertools.product(cfg["freqs"], cfg["amps"])
            count = len(cfg["freqs"]) * len(cfg["amps"])
            self.append_log(f"Preview: {count} freq/amp combos per block.")
            self.append_log(
                f"Rounds={cfg['rounds']}, blocks={cfg['blocks_total']}, repeat/combo={cfg['repeats_per_combo']}, "
                f"channel-map={cfg['channels']}"
            )
            for freq_hz, amp_v in itertools.islice(combos, 10):
                self.append_log(f"  freq={freq_hz} Hz, amp={amp_v} V")
            if count > 10:
                self.append_log("  ...")
        except Exception as exc:
            QMessageBox.warning(self, "Invalid Input", str(exc))

    def start_protocol(self):
        if self.worker and self.worker.isRunning():
            QMessageBox.warning(self, "Running", "Protocol is already running.")
            return
        try:
            cfg = self.collect_config()
        except Exception as exc:
            QMessageBox.warning(self, "Invalid Input", str(exc))
            return

        self.log_box.clear()
        self.append_log("Starting protocol...")
        self.append_log(f"Output folder: {cfg['base_dir']}")
        self.append_log(f"Frequencies: {cfg['freqs']}")
        self.append_log(f"Amplitudes: {cfg['amps']}")
        self.append_log(f"Channel mapping: {cfg['channels']}")
        if cfg["block_switch_enabled"]:
            self.append_log(f"Block switcher COM: {cfg['block_switch_port']} @ 9600")
        else:
            self.append_log("Block switcher disabled")

        self.progress_label.setText("Status: Running...")
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.preview_btn.setEnabled(False)

        self.worker = ProtocolWorker(cfg)
        self.worker.log.connect(self.append_log)
        self.worker.progress.connect(self.progress_label.setText)
        self.worker.block_changed.connect(self.block_changed)
        self.worker.finished.connect(self.protocol_done)
        self.worker.start()

    def stop_protocol(self):
        if self.worker and self.worker.isRunning():
            self.append_log("Stop requested...")
            self.worker.stop()

    def protocol_done(self):
        ok = self.worker.success
        self.progress_label.setText("Status: Done" if ok else "Status: Stopped / Error")
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.preview_btn.setEnabled(True)

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            self.worker.wait()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    page = ProtocolRunnerPage()
    page.resize(1100, 820)
    page.show()
    sys.exit(app.exec())
