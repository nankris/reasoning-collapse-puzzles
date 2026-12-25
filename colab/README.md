# Fresh six-disk Hanoi transition

`hanoi_transition.py` runs the frozen protocol in `../PLAN.md`. `transition_manifest.json` contains the 80 confirmation and two excluded pilot requests. Model and tokenizer revisions are pinned in the runner. No GPU inference has been performed for this follow-up.

On a configured T4, run from the repository root:
```
python colab/hanoi_transition.py --phase pilot --output /path/to/drive/pilot.jsonl
python colab/hanoi_transition.py --phase confirm --output /path/to/drive/answers.jsonl
python colab/hanoi_transition.py --phase analyze --output /path/to/drive/answers.jsonl
```
Apply an external cumulative time limit as specified in the execution instructions accompanying the article. Each finished answer is appended and flushed; resume skips saved request keys. Analysis emits `analysis.json` and `diagnostics.jsonl` beside the input. A partial primary sample cannot receive a decisive verdict. `check_analysis.py` and `analysis_checks.json` cover constructed decision-boundary cases only.

Dependencies for T4: vLLM 0.8.5, torch 2.6.0, transformers 4.51.3, numpy 2.2.6, matplotlib 3.10.8. Use Python 3.11 or 3.12 (vLLM 0.8.5 requires Python <3.13). On a Python 3.13 Colab runtime, install the same pins into a 3.12 virtualenv (`uv venv --seed --python 3.12 /content/py312`, then `uv pip install --python /content/py312/bin/python ...`) and run the commands above with `/content/py312/bin/python` instead of `python`. Hardware execution remains untested; complete the excluded pilot and throughput feasibility check before confirmation.
