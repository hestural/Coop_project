# ElectroLab Suite

ElectroLab Suite is a Windows desktop application for configuring, running, and reviewing automated electrochemistry experiments with PalmSens instruments. Its current workflow focuses on square-wave voltammetry (SWV), multi-channel measurements, and optional serial control of an external block switcher.

## Features

- Discover and run measurements on connected PalmSens instruments.
- Configure SWV frequency, amplitude, current range, pretreatment, and potential settings.
- Sweep combinations across rounds, blocks, channels, and repeats.
- Control an optional serial block switcher at 9600 baud.
- Preview the number of measurement combinations before starting.
- Save each result as both CSV and PalmSens session (`.pssession`) files.
- Browse CSV and Excel data and open selected files in the plotting workspace.
- Restore the plotting workspace between sessions.

## Project status

ElectroLab Suite is under active development. The current application version is `v0.1.0`.

## Requirements

- Windows
- A Python version supported by the installed PyPalmSens release
- PalmSens drivers (installed with PSTrace, MultiTrace, PSTrace Xpress, or the standalone driver installer)
- A compatible PalmSens instrument
- An optional serial block-switching controller

## Setup

Create and activate a virtual environment from the project directory:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Using `python -m pip` ensures dependencies are installed into the active virtual environment.

## Run

```powershell
python main.py
```

## Basic workflow

1. Connect the PalmSens instrument and, if used, the serial block switcher.
2. Open the Control Panel and choose an output folder.
3. Select the switcher COM port or disable block switching.
4. Configure the sweep and SWV parameters.
5. Select **Preview** to review the planned combinations.
6. Select **Start** to run the protocol; use **Stop** to cancel it safely.
7. Browse and plot saved results from the File Explorer.

## Output structure

Measurements are grouped by block and channel:

```text
<output-folder>/
  B01/
    CH01/
      R01_B01_CH01_freq_100Hz_amp_0p010V_rep_01.csv
      R01_B01_CH01_freq_100Hz_amp_0p010V_rep_01.pssession
```

## Build a Windows executable

PyInstaller is included in the development dependencies. Build with:

```powershell
pyinstaller lab_project.spec
```

The executable is written to `dist/ElectroLabSuite.exe`.

## Repository notes

Generated files such as virtual environments, build output, measurement data, plot state, and Python bytecode (`__pycache__` and `.pyc`) are excluded from version control.
