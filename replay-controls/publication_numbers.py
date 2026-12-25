"""Save pooled publication endpoints from the replay diagnostics."""
import json
from pathlib import Path
from analyze import rate
R=Path(__file__).resolve().parent
rows=[json.loads(l) for l in (R/'results/per_response.jsonl').read_text().splitlines()]
programs=[r for r in rows if r['arm']=='program']
result={'programs':rate(sum(r['correct'] for r in programs),len(programs))}
for mode in [False,True]:
    g=[r for r in rows if r['arm']=='moves' and r['n']>=8 and r['thinking']==mode]
    result['large_thinking_'+str(mode)]=dict(solved=rate(sum(r['correct'] for r in g),len(g)),early=rate(sum(r['early_illegal'] for r in g),len(g)))
result['first_error_five_count']=sum(r.get('first_illegal')==5 for r in rows if r['n']>=8)
(R/'results/publication_numbers.json').write_text(json.dumps(result,indent=2))
