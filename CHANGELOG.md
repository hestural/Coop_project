# ElectroLab Suite

## v0.2.0-rc.1 (local candidate)

- Validate 4 or 12 instrument and measurement channels before labeling output. Results are independent of pool order.
- Preserve fractional frequency and amplitude settings and isolate each acquisition in a new directory. The new paths differ from earlier releases.
- Record the run configuration, measurement index, expected counts and failure status. Session write errors stop the run.
- Finish the current batch on cancellation. Wait for the worker during shutdown and use timed serial reads.
- Restore saved plot axes, export PNGs, support Excel readers and hide the unfinished AI control.
- Pin the Windows build environment and include PyPalmSens and Python.NET resources.

### Validation record to complete before publication

Record the source revision and executable hash, operator, date, instrument IDs, firmware, driver and controller versions, physical wiring diagram, reference method and acceptance criteria. Retain original data with the record.

- [ ] Start on a separate Windows machine without Python. Verify drivers and .NET availability.
- [ ] Verify channel identity against known distinguishable inputs for each supported layout with synchronization both on and off. Confirm SDK measurement channels are numbered 1 through N.
- [ ] Confirm physical block transitions, controller replies and settling times. The displayed protocol block is a command target.
- [ ] Compare data, units and timing with a reference acquisition under equivalent conditions. Define tolerances with the study team before comparison.
- [ ] Repeat a run in the same folder. Check unique paths, row counts, units and CSV values against reopened PalmSens session files.
- [ ] Exercise Stop, close, disconnect and write failures. Confirm partial results remain distinguishable from complete runs.
- [ ] Review study-specific example data, attribution, redistribution permissions and citation details before sharing.

Automated tests simulate hardware and session serialization. They cannot establish physical mapping, measurement accuracy or session compatibility.
