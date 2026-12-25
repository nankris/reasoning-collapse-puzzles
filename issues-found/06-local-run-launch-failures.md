# Local measurement launch dependencies

The first full replay launch failed before analysis because `/usr/bin/time` is absent. A subsequent edit command used an unavailable unqualified `python` executable. Neither failure changed data or produced model outputs.

The successful run uses the explicit Python environment and measures elapsed time plus peak resident memory through Python's standard library. Evidence: `replay-controls/run.log` and `replay-controls/results/summary.json`. Full replay took approximately 3.93 seconds of measured wall time and peaked at 95,772 KiB resident memory. These failures are resolved; no failed measurement is included in the results.
