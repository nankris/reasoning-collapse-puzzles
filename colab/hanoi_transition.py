"""Fresh Hanoi transition test. Run from the repository root on a T4."""
import argparse, json, os, random, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'complete-run/scripts'))
from puzzles import instance,prompt,grade
MODEL='Qwen/Qwen3-8B-AWQ'
REVISION='4da05a8edb55c6046cce958586c33b61da07bb79'
def requests():
    rows=[]
    for cell,n,thinking,arm,total,cap in [('transition',6,True,'moves',30,16384),('enumeration',8,False,'moves',20,3072),('program_on',8,True,'program',15,3072),('program_off',8,False,'program',15,3072),('pilot_on',6,True,'moves',1,16384),('pilot_off',8,False,'moves',1,3072)]:
      for j in range(total):
        seed=7300000+1000*len(rows)+j
        rows.append(dict(id=f'{cell}:{j}',cell=cell,n=n,thinking=thinking,arm=arm,seed=seed,instance=instance('hanoi',n,seed),cap=cap))
    random.Random(20261024).shuffle(rows)
    return rows

def analyze(path):
    sys.path.insert(0,str(ROOT/'replay-controls'))
    from analyze import diagnose,rate
    raw=[json.loads(l) for l in path.read_text().splitlines()]; assert len({r['id'] for r in raw})==len(raw)
    rows=[dict(diagnose(r),cell=r['cell']) for r in raw]
    result={}
    for cell,total in [('transition',30),('enumeration',20),('program_on',15),('program_off',15)]:
      g=[r for r in rows if r['cell']==cell];failed=[r for r in g if not r['correct']]
      early=sum(r.get('first_illegal') is not None and r['first_illegal']<=6 for r in failed) if cell=='transition' else None
      result[cell]=dict(saved=len(g),planned=total,solved=rate(sum(r['correct'] for r in g),len(g)))
      if cell=='transition':
        ep=rate(early,len(failed));ci=ep['ci95']
        verdict='INCONCLUSIVE'
        if len(g)==total and ci:
          if ci[0]>.5:verdict='SUPPORTS majority early-illegal among failures'
          elif ci[1]<.5:verdict='OPPOSES majority early-illegal among failures'
        result[cell].update(early_among_failures=ep,verdict=verdict,late_or_cut=len(failed)-early)
    path.with_name('analysis.json').write_text(json.dumps(result,indent=2))
    path.with_name('diagnostics.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    print(json.dumps(result,indent=2))

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--phase',choices=['pilot','confirm','analyze','manifest'],required=True);a=p.parse_args();a.output.parent.mkdir(parents=True,exist_ok=True)
    if a.phase=='analyze':analyze(a.output);return
    manifest=requests()
    if a.phase=='manifest':a.output.write_text(json.dumps(manifest,indent=2));return
    done={r['id'] for r in map(json.loads,a.output.read_text().splitlines())} if a.output.exists() else set()
    pending=[r for r in manifest if r['cell'].startswith('pilot')==(a.phase=='pilot') and r['id'] not in done]
    if not pending:print('All requested answers already saved');return
    os.environ['VLLM_USE_V1']='0'
    import torch
    torch.set_num_threads(2)
    from vllm import LLM,SamplingParams
    llm=LLM(model=MODEL,revision=REVISION,tokenizer_revision=REVISION,dtype='half',quantization='awq',max_model_len=17408,max_num_seqs=2,max_num_batched_tokens=2048,gpu_memory_utilization=.88,enforce_eager=True,enable_chunked_prefill=True,seed=20261024)
    tok=llm.get_tokenizer();engine=llm.llm_engine;lookup={}
    for r in pending:
      rendered=tok.apply_chat_template([{'role':'user','content':prompt(r['instance'],r['arm'])}],tokenize=False,add_generation_prompt=True,enable_thinking=r['thinking'])
      lookup[r['id']]=dict(r,prompt=rendered)
      engine.add_request(r['id'],rendered,SamplingParams(temperature=.6,top_p=.95,top_k=20,max_tokens=r['cap'],seed=r['seed']))
    start=time.monotonic()
    with a.output.open('a') as f:
      while engine.has_unfinished_requests():
       for o in engine.step():
        if not o.finished:continue
        r=lookup[o.request_id];sample=o.outputs[0];text=sample.text
        final=text.split('</think>',1)[-1] if '</think>' in text else ('' if r['thinking'] else text)
        ok,reason,valid=grade(final,r['instance'],r['arm'])
        r.update(output=text,correct=ok,verifier_reason=reason,valid_moves=valid,truncated=sample.finish_reason=='length',finish_reason=sample.finish_reason,output_tokens=len(sample.token_ids),elapsed_seconds=time.monotonic()-start,model=MODEL,revision=REVISION,activation_dtype='float16')
        f.write(json.dumps(r)+'\n');f.flush();os.fsync(f.fileno());print(r['id'],r['output_tokens'],round(r['elapsed_seconds'],1),flush=True)
if __name__=='__main__':main()
