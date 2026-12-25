"""CPU checks of frozen GPU decision boundaries, using constructed outputs only."""
import contextlib,io,json,tempfile
from pathlib import Path
from hanoi_transition import analyze, requests
plan=requests();assert len(plan)==82 and len({r['id'] for r in plan})==82
assert len({r['seed'] for r in plan})==82
checks=[]
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/'answers.jsonl'
    for total,early,expected in [(30,21,'SUPPORTS'),(30,20,'INCONCLUSIVE'),(30,9,'OPPOSES'),(29,29,'INCONCLUSIVE')]:
      rows=[]
      for i in range(total):
        x=dict(family='hanoi',n=6,labels=['A','B','C'])
        text='</think>[["A","B"],["A","B"]]' if i<early else 'thinking without a final answer'
        rows.append(dict(id=f'constructed:{i}',n=6,thinking=True,arm='moves',cell='transition',instance=x,output=text,correct=False,truncated=True))
      path.write_text(''.join(json.dumps(r)+'\n' for r in rows))
      with contextlib.redirect_stdout(io.StringIO()):analyze(path)
      result=json.loads(path.with_name('analysis.json').read_text())['transition']
      assert result['verdict'].startswith(expected),result
      checks.append(dict(total=total,early=early,result=result))
Path(__file__).with_name('analysis_checks.json').write_text(json.dumps(checks,indent=2))
print('Manifest uniqueness and four frozen decision-boundary cases pass; no model inference.')
