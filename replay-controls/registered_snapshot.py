"""Reapply the unchanged registered analysis without overwriting historical files."""
import importlib.util,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'complete-run/scripts'))
spec=importlib.util.spec_from_file_location('frozen_hypotheses',root/'complete-run/scripts/hypotheses.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as td:
    p=Path(td);(p/'results').mkdir()
    for name in ['confirm.jsonl','preregistration.json']:
        (p/'results'/name).symlink_to(root/'complete-run/results'/name)
    m.R=p;m.main()
    (root/'replay-controls/results/hypothesis_results.json').write_text((p/'results/hypothesis_results.json').read_text())
