"""Exploratory replay of immutable saved answers; no inference."""
import argparse, collections, hashlib, itertools, json, math, re, sys, time, resource
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'complete-run/scripts'))
from puzzles import verify, grade, canonical, extract
PAIR=re.compile(r'\[\s*"([^"\\]*)"\s*,\s*"([^"\\]*)"\s*\]')
def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;d=1+z*z/n
    m=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [max(0,m-h),min(1,m+h)]
def rate(k,n):return dict(k=int(k),n=n,ci95=wilson(k,n))
def diagnose(r):
    out=r['output']; final=out.split('</think>',1)[-1] if '</think>' in out else ('' if r['thinking'] else out)
    ok,why,count=grade(final,r['instance'],r['arm'])
    d={k:r[k] for k in ('id','n','thinking','arm','truncated')}
    d.update(correct=bool(ok),grade_reason=why,grade_matches=bool(ok)==r['correct'])
    if r['arm']=='program':return d
    pairs=[list(p) for p in PAIR.findall(final)]
    relaxed,reason,prefix=verify(r['instance'],pairs)
    illegal=reason not in ('solved','incomplete_goal')
    first=prefix+1 if illegal else None
    best=any(verify(dict(r['instance'],labels=list(labels)),pairs)[0] for labels in itertools.permutations(r['instance']['labels']))
    tail=pairs[-60:];period=next((p for p in range(1,13) if len(tail)==60 and all(tail[i]==tail[i-p] for i in range(p,60))),None)
    d.update(pair_solved=relaxed,best_role_solved=best,reason=reason if pairs else 'no_final_pairs',pairs=len(pairs),legal_prefix=prefix,first_illegal=first,early_illegal=first is not None and first<=math.floor(.1*(2**r['n']-1)),loop_period=period,no_final_answer=not final.strip())
    return d

def controls():
    rows=[]
    for n in range(3,11):
      for labels in itertools.permutations(['A','B','C']):
        x=dict(family='hanoi',n=n,labels=list(labels));a,b,c=labels; sol=canonical(n,a,b,c)
        variants={'exact':(sol,True,'solved'),'short':(sol[:-1],False,'incomplete_goal'),'same_peg':([[a,a]]+sol,False,'bad_peg'),'larger_on_smaller':([[a,b],[a,b]],False,'larger_on_smaller')}
        for name,(moves,ok,reason) in variants.items():
          result=verify(x,moves);assert result[:2]==(ok,reason),(name,result)
          rows.append(dict(instance=x,variant=name,moves=moves,result=result))
        for name,text,expected in [('cut_json',json.dumps(sol)[:-1],False),('fenced','```json\n'+json.dumps(sol)+'\n```',True),('lowercase',json.dumps(sol).lower(),False)]:
          result=grade(text,x,'moves');assert result[0]==expected
          rows.append(dict(instance=x,variant=name,text=text,result=result))
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int);p.add_argument('--out',default=str(ROOT/'replay-controls/results'));args=p.parse_args()
    start=time.perf_counter(); out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    raw=ROOT/'complete-run/results/confirm.jsonl'; rows=[]
    with raw.open() as f:
      for i,line in enumerate(f):
        if args.limit and i>=args.limit:break
        rows.append(diagnose(json.loads(line)))
    assert all(r['grade_matches'] for r in rows)
    tests=controls()
    for name,items in [('per_response',rows),('controls',tests)]:
      (out/(name+'.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in items))
    cells=[]
    for key in sorted({(r['n'],r['thinking'],r['arm']) for r in rows}):
      g=[r for r in rows if (r['n'],r['thinking'],r['arm'])==key]
      cells.append(dict(n=key[0],thinking=key[1],arm=key[2],accuracy=rate(sum(r['correct'] for r in g),len(g)),capped=sum(r['truncated'] for r in g),pair_solved=sum(r.get('pair_solved',False) for r in g),best_role_solved=sum(r.get('best_role_solved',False) for r in g)))
    large=[r for r in rows if r['arm']=='moves' and r['n']>=8];illegal=[r for r in large if r['first_illegal'] is not None]
    summ=dict(records=len(rows),sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),grade_mismatches=0,control_cases=len(tests),cells=cells,registered_verdicts={h:'INCONCLUSIVE: required sample incomplete' for h in ['H1','H2','H3','H4']})
    if large:
      strata=[[r['first_illegal'] for r in illegal if (r['n'],r['thinking'])==key] for key in sorted({(r['n'],r['thinking']) for r in illegal})]
      rng=np.random.default_rng(20261024)
      med=np.median(np.concatenate([rng.choice(s,size=(10000,len(s)),replace=True) for s in strata],axis=1),axis=1)
      summ['large']=dict(responses=len(large),accuracy=rate(sum(r['correct'] for r in large),len(large)),early=rate(sum(r['early_illegal'] for r in large),len(large)),looping=rate(sum(r['loop_period'] is not None for r in large),len(large)),no_final_answer=sum(r['no_final_answer'] for r in large),illegal_answers=len(illegal),median_first_illegal=float(np.median([r['first_illegal'] for r in illegal])),max_first_illegal=max(r['first_illegal'] for r in illegal),median_ci95=np.quantile(med,[.025,.975]).tolist(),reasons=dict(collections.Counter(r['reason'] for r in large)),pair_solved=sum(r['pair_solved'] for r in large),best_role_solved=sum(r['best_role_solved'] for r in large),periods=dict(collections.Counter(r['loop_period'] for r in large if r['loop_period'])))
      fig,ax=plt.subplots(figsize=(8,4.5));counts=collections.Counter(r['first_illegal'] for r in illegal);ax.bar(list(counts),list(counts.values()),color='#27667c');ax.set(xlabel='First illegal move (one-based index)',ylabel='Saved answers',title=f'Large Hanoi: {len(illegal)} illegal answers; {summ["large"]["no_final_answer"]} without a final answer');ax.set_xticks(range(1,14));fig.tight_layout();fig.savefig(out/'first_error.png',dpi=170);plt.close(fig)
    summ['elapsed_seconds']=time.perf_counter()-start
    summ['peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    (out/'summary.json').write_text(json.dumps(summ,indent=2));print(json.dumps(summ,indent=2))
if __name__=='__main__':main()
