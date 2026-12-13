import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch, Mock

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import pandas as pd
from PySide6.QtWidgets import QApplication
from ui.pages import runner as r
from ui.main_window import MainWindow
from ui.pages.multiplexer import SerialReader
from ui.pages.real_time_plot import RealTimePlotPage

app = QApplication.instance() or QApplication([])


class Manager:
    """Exercise the SDK pool and its real sync ordering without opening hardware."""
    def __init__(self, ch):
        self.instrument = SimpleNamespace(channel=ch, id=f"test CH{ch}", name="test")

    def validate_method(self, method):
        pass

    def _initiate_hardware_sync_follower_channel(self, **kwargs):
        return r.asyncio.sleep(0), self.measure()

    async def measure(self, *args, **kwargs):
        ch = self.instrument.channel
        dataset = SimpleNamespace(to_dataframe=lambda: pd.DataFrame({"physical": [ch]}))
        return SimpleNamespace(channel=ch, dataset=dataset)


class Release(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        with patch.object(r, "list_serial_ports", return_value=[]):
            self.page = p = r.ProtocolRunnerPage()
        self.addCleanup(p.close)
        p.block_switch_enabled_check.setChecked(False)
        p.base_dir_line.setText(tmp.name)
        p.blocks_total_spin.setValue(1)
        p.freq_list_line.setText("100.1,100.9")
        p.amp_custom_line.setText("0.0101,0.0102")
        p.wait_time_line.setText("0")

    def simulate(self, size, sync, stop=False, fail=False):
        self.page.hardsync_check.setChecked(sync)
        self.page.is_12ch_check.setChecked(size == 12)
        worker = r.ProtocolWorker(self.page.collect_config())
        managers = [Manager(ch) for ch in range(size, 0, -1)]
        pool = r.ps.InstrumentPoolAsync(managers)

        def save(path, items):
            if fail:
                raise IOError("session failed")
            Path(path).write_bytes(b"mock")
            if stop:
                worker.stop()

        before = set(self.root.iterdir())
        with patch.object(r.ps, "discover_async", AsyncMock(return_value=[m.instrument for m in managers])), \
                patch.object(r.ps, "InstrumentPoolAsync") as factory, \
                patch.object(r.ps, "save_session_file", save):
            factory.return_value.__aenter__.return_value = pool
            worker.run()
        folder, = set(self.root.iterdir()) - before
        return folder, json.loads((folder / "run.json").read_text())

    def test_mapping_and_collisions(self):
        for size in (4, 12):
            for sync in (True, False):
                with self.subTest(size=size, sync=sync):
                    folder, info = self.simulate(size, sync)
                    self.assertEqual(info["status"], "complete", info)
                    self.assertEqual(info["saved"], 4 * size)
                    for path in folder.rglob("*.csv"):
                        self.assertEqual(int(path.parent.name[2:]), pd.read_csv(path).physical[0])
                    self.assertEqual(len(list(folder.rglob("*.pssession"))), size * 4)

    def test_stop_preserves_current_batch(self):
        _, info = self.simulate(4, False, stop=True)
        self.assertEqual((info["status"], info["saved"]), ("cancelled", 4))

    def test_session_failure(self):
        folder, info = self.simulate(4, True, fail=True)
        self.assertEqual(info["status"], "failed")
        self.assertIn("session failed", info["error"])
        self.assertEqual(len(list(folder.rglob("*.csv"))), 1)

    def test_channel_mismatch(self):
        for channels in ([1, 2, 2, 4], [1, 2], [0, 1, 2, 3]):
            with self.assertRaises(ValueError):
                r.by_channel([Manager(i).instrument for i in channels], [1, 2, 3, 4])

    def test_invalid_input(self):
        for value in ("nan", "inf", "0", "-1", "1,1"):
            self.page.freq_list_line.setText(value)
            with self.assertRaises(ValueError):
                self.page.collect_config()
        self.assertEqual(r.build_amplitudes_from_range(10, 20, 5), [.01, .015, .02])

    def test_plot(self):
        path = self.root / "example.xlsx"
        pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]}).to_excel(path, index=False)
        with patch.object(RealTimePlotPage, "STATE_FILE", str(self.root / "state.json")):
            page = RealTimePlotPage()
            page.add_plot_card(str(path))
            page.cards[0].ybox.setCurrentText("c")
            restored = RealTimePlotPage()
            self.assertEqual(restored.cards[0].ybox.currentText(), "c")
            png = self.root / "test.png"
            with patch("ui.pages.plot_card.QFileDialog.getSaveFileName", return_value=(str(png), "")):
                restored.cards[0].export_plot()
            self.assertTrue(png.read_bytes().startswith(b"\x89PNG"))

    def test_shutdown(self):
        with patch.object(RealTimePlotPage, "STATE_FILE", str(self.root / "state.json")), \
                patch("serial.tools.list_ports.comports", return_value=[]), \
                patch("ui.pages.fileexplorer.FileExplorerPage.refresh_file_list"):
            window = MainWindow()
            window.mutiplexer.update_textbox("Received block 2")
            self.assertEqual(window.current_block_label.text(), "Block: 2")
            worker = window.control_panel_page.worker = Mock()
            worker.isRunning.return_value = True
            self.assertFalse(window.close())
            worker.stop.assert_called_once()
            worker.isRunning.return_value = False
            self.assertTrue(window.close())

    def test_serial_timeout_and_disconnect(self):
        port = Mock(is_open=True)
        port.readline.side_effect = [b"", b"Received block 3\n", OSError("unplugged")]
        reader = SerialReader(port)
        messages, errors = [], []
        reader.data_received.connect(messages.append)
        reader.failed.connect(errors.append)
        reader.run()
        self.assertEqual(messages, ["Received block 3"])
        self.assertEqual(errors, ["unplugged"])

    def test_repeat_runs_and_index(self):
        first, _ = self.simulate(4, False)
        second, _ = self.simulate(4, False)
        self.assertNotEqual(first, second)
        for folder in (first, second):
            rows = [json.loads(line) for line in (folder / "measurements.jsonl").read_text().splitlines()]
            self.assertEqual(len({row["csv"] for row in rows}), 16)
            for row in rows:
                self.assertTrue((folder / row["csv"]).is_file())
                self.assertTrue((folder / row["session"]).is_file())
