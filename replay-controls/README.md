# Corrected Hanoi replay and representation controls

Frozen rules: [PLAN.md](../PLAN.md). No new model inference. Original answers remain in `complete-run/results/confirm.jsonl`.

Run with Python 3.11, numpy 2.5.4 and matplotlib 3.11.2:
```
OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false python replay-controls/analyze.py
```
The script imports the historical verifier, saves per-response diagnostics and all control stimuli, checks every original grade, and writes an authoritative descriptive snapshot from all retained responses. Pair extraction relaxes JSON syntax; it is not the registered accuracy metric. Best-role accuracy allows all six assignments of existing labels to source, target and auxiliary, and is a diagnostic upper bound. Neither intervention changes the generated sequence. Confidence intervals describe sampled outputs under this recipe, not independent puzzle families. Historical summaries are preserved and may contain stale counts.

Reapply the original registered hypotheses without changing old results:
```
python replay-controls/registered_snapshot.py
```
Render the publication tables using the shared `table2png.py` renderer:
```
python replay-controls/render.py /path/to/images
```
Raw derived diagnostics are in `results/per_response.jsonl`; constructed stimuli and verifier outputs in `results/controls.jsonl`. Input SHA-256 is in `results/summary.json`. The plot is `results/first_error.png`; CSVs save the exact table cells. The empty `figures/` directory is reserved for additional plots.

Observed full-run cost: 3.93 seconds wall time, 95,772 KiB peak RSS, two-thread limit. The 12-record pilot took 0.32 seconds excluding imports. All 417 original grades match; all 336 constructed cases pass. Large answers: 133/137 early illegal (Wilson 92.7–98.9%), four no-final-answer; median first illegal index 5 (stratified bootstrap [5,5]), max 12. Neither formatting relaxation nor reassigned peg roles solves any of the 137. Exact periodic tails occur in 131/137 (Wilson 90.8–98.0%), with period three in 102. These are descriptive, correlated outputs from isomorphic problems, not independent puzzle families.

`publication_numbers.py` derives pooled program and thinking-mode endpoints in `results/publication_numbers.json`. `colab/check_analysis.py` checks the fresh-test decision boundary on constructed answers only; those checks are not GPU results.
