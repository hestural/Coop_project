# ElectroLab Suite

ElectroLab Suite is a Windows desktop application for configuring, running, and reviewing automated electrochemistry experiments with PalmSens instruments. Its current workflow focuses on square-wave voltammetry (SWV), multi-channel measurements, and optional serial control of an external block switcher.

## v0.2.0-rc.1

This release candidate targets one PalmSens multichannel instrument with all four or all twelve channels present. Physical channel identity, timing and switching still need bench verification. Single-channel and partially populated configurations are rejected.

## Windows setup

Use 64-bit Python 3.11 (development build tested with 3.11.18). Install the PalmSens drivers and the Windows .NET Framework runtime required by PyPalmSens 1.11.0. Start in the repository root with a fresh environment.

```powershell
py -3.11 -m venv venv311
.\venv311\Scripts\python.exe -m pip install -r requirements.txt
.\venv311\Scripts\python.exe main.py
```

For the packaged version, extract the ZIP into a writable folder and launch ElectroLabSuite.exe. Hardware drivers and the .NET runtime are still needed. The application uses the working directory for data/ and plot_state.json.

## Acquisition

1. In Control Panel, choose an output directory. Select the controller COM port or clear **Enable block switcher**. Disconnect the manual Multiplexer monitor before automated switching. With switching disabled, each block is a logical repeat on the same wiring.
2. Select the channel layout and synchronization mode. Enter frequency in Hz. Amplitude range fields use mV. A custom list overrides them and uses V. Enter potentials in V and delays in seconds.
3. Use **Preview** to check the sweep. The wait estimate excludes acquisition, switching, settling and file I/O.
4. Select **Start**. The loop order is round, block, frequency, amplitude, repeat. For each block the optional controller receives its decimal number followed by a newline at 9600 baud. The runner waits for the configured settling interval. It does not verify a hardware acknowledgement.
5. **Stop** requests cancellation. An in-flight measurement may take time to finish. The application saves the returned batch before stopping. Closing the window also waits for the worker. A stalled SDK call can delay shutdown.

## Data and traceability

Each start creates a new folder. For example, 100.1 Hz and 10 mV produce

```text
run_<UTC>_<id>/
  run.json
  measurements.jsonl
  B01/CH01/
    R01_B01_CH01_freq_100p1Hz_amp_0p01V_rep_01.csv
    R01_B01_CH01_freq_100p1Hz_amp_0p01V_rep_01.pssession
```

The runner validates discovered channel IDs, then assigns each result by its SDK measurement channel. Missing, duplicate or unexpected labels stop the run. Verify the physical wiring before interpreting labels. Previous releases used positional mapping, which can mislabel files when synchronization is disabled or discovery order changes. Earlier filenames also truncated frequencies and rounded amplitudes. Preserve original files and check their provenance before reuse.

Check run.json for configuration, UTC timestamps, software versions, instrument IDs, status and counts. Expected pairs equal rounds × blocks × frequencies × amplitudes × repeats × channels. Each completed pair adds a row to measurements.jsonl. A failed session write can leave an unpaired CSV. Treat running, failed or cancelled folders as incomplete. Check paths and identifiers before sharing data.

In **File Explorer**, select the channel folder and click the plot icon on a CSV or Excel file. **Real-Time Plot** displays saved files. Choose axes and click Plot. Previews show up to 300 rows. Click a preview for the full plot or export a full PNG.

## Tests and packaging

```powershell
.\venv311\Scripts\python.exe -B -m unittest discover -s tests -v
.\venv311\Scripts\python.exe -m PyInstaller lab_project.spec
.\dist\ElectroLabSuite.exe --smoke-test
```

The smoke test initializes the window and an SWV method without starting acquisition. See [release notes and validation checklist](CHANGELOG.md) before using results in research.
