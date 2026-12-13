"""Run provenance and measurement identity. All timestamps are UTC."""
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from uuid import uuid4

APP_VERSION = "v0.2.0-rc.1"


def now():
    return datetime.now(timezone.utc).isoformat()


def by_channel(items, expected):
    channels = [getattr(item, "channel", None) for item in items]
    if len(channels) != len(expected) or set(channels) != set(expected):
        raise ValueError(f"Expected channels {expected}, received {channels}. Check wiring and layout.")
    return dict(zip(channels, items))


def decimal_tag(value):
    return str(value).removesuffix(".0").replace(".", "p")


class Run:
    def __init__(self, cfg, sdk):
        self.path = Path(cfg["base_dir"]) / (datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ_") + uuid4().hex[:10])
        self.path.mkdir(parents=True, exist_ok=False)
        self.info = dict(started=now(), version=APP_VERSION, python=platform.python_version(),
                         pypalmsens=sdk, config=cfg, status="running", saved=0,
                         expected=cfg["rounds"] * cfg["blocks_total"] * len(cfg["freqs"])
                         * len(cfg["amps"]) * cfg["repeats_per_combo"] * len(cfg["channels"]))
        self.update()

    def update(self, **changes):
        self.info.update(changes)
        tmp = self.path / "run.tmp"
        tmp.write_text(json.dumps(self.info, indent=2, allow_nan=False), encoding="utf-8")
        tmp.replace(self.path / "run.json")

    def save(self, measurement, channel, rnd, block, freq, amp, repeat, save_session):
        folder = self.path / f"B{block:02d}" / f"CH{channel:02d}"
        folder.mkdir(parents=True, exist_ok=True)
        stem = (f"R{rnd:02d}_B{block:02d}_CH{channel:02d}_freq_{decimal_tag(freq)}Hz"
                f"_amp_{decimal_tag(amp)}V_rep_{repeat:02d}")
        csv = folder / (stem + ".csv")
        session = folder / (stem + ".pssession")
        if session.exists():
            raise FileExistsError(session)
        frame = measurement.dataset.to_dataframe()
        if frame.empty:
            raise ValueError(f"Empty measurement for {stem}")
        frame.to_csv(csv, index=False, mode="x")
        save_session(str(session), [measurement])
        if not session.stat().st_size:
            raise IOError(f"Empty session for {stem}")
        with (self.path / "measurements.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(dict(saved=now(), channel=channel, round=rnd, block=block,
                                      frequency_hz=freq, amplitude_v=amp, repeat=repeat,
                                      rows=len(frame), csv=csv.relative_to(self.path).as_posix(),
                                      session=session.relative_to(self.path).as_posix())) + "\n")
        self.info["saved"] += 1
