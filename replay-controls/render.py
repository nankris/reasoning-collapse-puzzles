"""Render publication tables directly from saved replay results."""
import os
import argparse,csv,json,sys
from pathlib import Path
sys.path.insert(0, os.environ.get('TABLE2PNG_DIR', 'tig-tools'))  # optional local table renderer
from table2png import render_table
R=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('images',type=Path);a=p.parse_args();a.images.mkdir(exist_ok=True,parents=True)
s=json.loads((R/'results/summary.json').read_text())
def cell(n,th,arm='moves'):
 return next((c for c in s['cells'] if (c['n'],c['thinking'],c['arm'])==(n,th,arm)),None)
def fmt(c):
 if c is None:return 'Not observed'
 x=c['accuracy'];lo,hi=x['ci95'];return f"{x['k']}/{x['n']} ({100*lo:.1f}–{100*hi:.1f}%)"+(' · partial' if x['n']!=25 else '')
rows=[[str(n),str(2**n-1),fmt(cell(n,False)),fmt(cell(n,True))] for n in range(3,11)]
header=['Disks','Minimum moves','Thinking OFF: solved (95% CI)','Thinking ON: solved (95% CI)']
with (R/'results/accuracy.csv').open('w') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
render_table(header,rows,str(a.images/'hanoi_accuracy.png'),title='Saved move-list answers',footnote='Wilson intervals describe sampled outputs, not independent puzzle types. Partial cells may be selected by completion time.')
rows=[]
for label,n,th in [('Easy baseline: 3 disks, OFF',3,False),('Large puzzles: 8–10 disks, both modes',None,None)]:
 g=[c for c in s['cells'] if c['arm']=='moves' and ((c['n']>=8) if n is None else (c['n']==n and c['thinking']==th))];den=sum(c['accuracy']['n'] for c in g)
 rows.append([label,f"{sum(c['accuracy']['k'] for c in g)}/{den}",f"{sum(c['pair_solved'] for c in g)}/{den}",f"{sum(c['best_role_solved'] for c in g)}/{den}"])
header=['Saved answers','Original checker','Ignore JSON envelope','Also allow any peg roles']
with (R/'results/ablation.csv').open('w') as f:w=csv.writer(f);w.writerow(header);w.writerows(rows)
render_table(header,rows,str(a.images/'hanoi_ablation.png'),title='Can formatting or peg roles explain the failures?',footnote='Same generated sequences in every column. Any-role scoring is an intentionally generous diagnostic, not task accuracy.')
