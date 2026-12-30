"""R41 Wave 3 Full Transition Sweep — Continuous Batching on Colab T4.

Completes the exact missing cells of nankris/reasoning-collapse-puzzles:
- n=5 thinking ON (20 fresh -> completes partial 5/25 to 25)
- n=6 thinking ON (30 fresh -> exact pre-registered PLAN.md primary endpoint)
- n=7 thinking ON (25 fresh -> completes 3..10 transition cliff)
- n=8 thinking ON (13 fresh -> completes partial 12/25 to 25)
- n=6 thinking OFF (25 fresh, cap 3072)
- n=7 thinking OFF (25 fresh, cap 3072)
- n=6 & n=7 program controls (5 ON + 5 OFF each = 20 fresh, cap 3072)
Total: 158 fresh responses, randomized order, continuous batching, per-record fsync checkpoint.
"""
import argparse, ast, collections, json, os, random, re, subprocess, sys, time
from pathlib import Path

MODEL = "Qwen/Qwen3-8B-AWQ"
REVISION = "4da05a8edb55c6046cce958586c33b61da07bb79"

def instance(family, n, seed):
    r = random.Random(seed)
    labels = r.sample(['A','B','C','D','E','F','G','H','J','K','L','M'], 3)
    return dict(family=family, n=n, seed=seed, labels=labels, nonce=r.randrange(10**8))

def prompt(x, arm):
    n = x['n']; a, b, c = x['labels']
    s = (
        f"Tower of Hanoi. There are {n} disks, numbered 1 (smallest) to {n} (largest), "
        f"stacked legally on peg {a}. Pegs {b} and {c} are empty. Move the entire tower to peg {b}, "
        f"using {c} as auxiliary. Move one top disk at a time, never putting a larger disk on a smaller disk."
    )
    if arm == 'program':
        s += (
            " Output Python code only (optionally fenced), defining solve(n, source, target, auxiliary) "
            "returning a Python list of [from_peg,to_peg] pairs. No imports, input, print, or external dependencies. "
            "The evaluator calls your function with the puzzle's n and peg names. You may use recursion. "
            "Do not enumerate the move list in your answer."
        )
    else:
        s += (
            f' Output the complete solution as a JSON list of [from_peg,to_peg] pairs, e.g. [["{a}","{b}"]]. '
            f'No disk numbers. No abbreviations, ellipses, programs, or omitted moves. Only the final JSON list after your thinking. '
            f'The answer budget comfortably fits all {2**n-1} required moves in this format.'
        )
    return s + f"\nInstance identifier: {x['nonce']} (irrelevant to rules)."

def extract(text):
    text = text.strip()
    for i, c in enumerate(text):
        if c == '[':
            try:
                obj, _ = json.JSONDecoder().raw_decode(text[i:])
                if isinstance(obj, list) and (not obj or isinstance(obj[0], list)):
                    return obj
            except (ValueError, TypeError):
                pass
    raise ValueError('no_json_move_list')

def verify(x, moves):
    if not isinstance(moves, list):
        return False, 'not_list', 0
    n = x['n']; count = 0
    if len(moves) > 20000:
        return False, 'too_many_moves', 0
    a, b, c = x['labels']; pegs = {a: list(range(n, 0, -1)), b: [], c: []}
    for m in moves:
        if not isinstance(m, (list, tuple)) or len(m) != 2:
            return False, 'bad_move_format', count
        u, v = m
        if not isinstance(u, str) or not isinstance(v, str) or u not in pegs or v not in pegs or u == v:
            return False, 'bad_peg', count
        if not pegs[u]:
            return False, 'empty_source', count
        if pegs[v] and pegs[u][-1] > pegs[v][-1]:
            return False, 'larger_on_smaller', count
        pegs[v].append(pegs[u].pop()); count += 1
    ok = pegs[b] == list(range(n, 0, -1))
    return ok, 'solved' if ok else 'incomplete_goal', count

def run_program(text, x):
    blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', text, re.S)
    code = blocks[-1] if blocks else text.strip()
    tree = ast.parse(code)
    forbidden = (ast.Import, ast.ImportFrom, ast.ClassDef, ast.With, ast.AsyncFunctionDef)
    for z in ast.walk(tree):
        if (
            isinstance(z, forbidden)
            or (isinstance(z, ast.Attribute) and z.attr not in ('append', 'extend', 'copy'))
            or (isinstance(z, ast.Name) and z.id.startswith('__'))
        ):
            raise ValueError('unsafe_or_unsupported_code')
    runner = '''import json,resource,sys
resource.setrlimit(resource.RLIMIT_CPU,(2,2))
resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
d={"__builtins__":{k:__builtins__.__dict__[k] for k in ["range","len","list","tuple","min","max","abs","enumerate","zip","reversed","int","str","bool","sum"]}}
code,args=json.load(sys.stdin)
exec(compile(code,"<model>","exec"),d)
print(json.dumps(d["solve"](*args)))
'''
    p = subprocess.run([sys.executable, '-I', '-c', runner], input=json.dumps([code, [x['n'], *x['labels']]]), text=True, capture_output=True, timeout=4)
    if p.returncode:
        raise ValueError('program_execution_error:' + p.stderr[-120:])
    return json.loads(p.stdout)

def grade(text, x, arm):
    try:
        return verify(x, run_program(text, x) if arm == 'program' else extract(text))
    except Exception as e:
        return False, str(e)[:200], 0

PAIR = re.compile(r'\[\s*"([^"\\]*)"\s*,\s*"([^"\\]*)"\s*\]')

def quick_diag(r):
    out = r['output']
    final = out.split('</think>', 1)[-1] if '</think>' in out else ('' if r['thinking'] else out)
    if r['arm'] == 'program':
        return dict(first_illegal=None, loop_period=None, pairs=0, reason=r['verifier_reason'])
    pairs = [list(p) for p in PAIR.findall(final)]
    relaxed, reason, prefix = verify(r['instance'], pairs)
    illegal = reason not in ('solved', 'incomplete_goal')
    first = prefix + 1 if illegal else None
    tail = pairs[-60:]
    period = next((p for p in range(1, 13) if len(tail) == 60 and all(tail[i] == tail[i-p] for i in range(p, 60))), None)
    return dict(first_illegal=first, loop_period=period, pairs=len(pairs), reason=reason if pairs else 'no_final_pairs')

def build_manifest():
    specs = [
        ('n5_on', 5, True, 'moves', 20, 16384),
        ('n6_on', 6, True, 'moves', 30, 16384),
        ('n7_on', 7, True, 'moves', 25, 16384),
        ('n8_on', 8, True, 'moves', 13, 16384),
        ('n6_off', 6, False, 'moves', 25, 3072),
        ('n7_off', 7, False, 'moves', 25, 3072),
        ('n6_prog_on', 6, True, 'program', 5, 3072),
        ('n6_prog_off', 6, False, 'program', 5, 3072),
        ('n7_prog_on', 7, True, 'program', 5, 3072),
        ('n7_prog_off', 7, False, 'program', 5, 3072),
    ]
    rows = []
    for cell, n, thinking, arm, total, cap in specs:
        for j in range(total):
            seed = 8500000 + 1000 * len(rows) + j
            rows.append(dict(
                id=f'{cell}:{j}', cell=cell, n=n, thinking=thinking,
                arm=arm, seed=seed, instance=instance('hanoi', n, seed), cap=cap
            ))
    random.Random(20261229).shuffle(rows)
    return rows

def main():
    out_path = Path("/content/r41_confirm.jsonl")
    manifest = build_manifest()
    done = set()
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            if line.strip():
                done.add(json.loads(line)['id'])
    pending = [r for r in manifest if r['id'] not in done]
    print(f"[R41-FULL] total={len(manifest)} done={len(done)} pending={len(pending)}", flush=True)
    if not pending:
        print("[R41-FULL] Already complete!", flush=True)
        return

    import torch
    gpu_name = torch.cuda.get_device_name(0)
    print(f"[R41-FULL] GPU={gpu_name} VRAM={torch.cuda.get_device_properties(0).total_memory/1e9:.2f}GB", flush=True)

    # Use vLLM engine with continuous batching + CUDA graphs (no VLLM_USE_V1=0 override!)
    from vllm import LLM, SamplingParams
    t0 = time.monotonic()
    llm = LLM(
        model=MODEL,
        revision=REVISION,
        tokenizer_revision=REVISION,
        dtype="half",
        quantization="awq",
        max_model_len=17408,
        max_num_seqs=8,
        gpu_memory_utilization=0.92,
        enforce_eager=False,
        seed=20261229,
    )
    tok = llm.get_tokenizer()
    engine = llm.llm_engine
    print(f"[R41-FULL] Loaded in {time.monotonic()-t0:.1f}s (engine={type(engine).__name__})", flush=True)

    # Queue in waves of 24 into continuous batching so memory stays smooth and completions stream fast
    start = time.monotonic()
    total_toks = 0
    completed = 0
    cell_stats = collections.defaultdict(lambda: [0, 0])

    with out_path.open('a') as f:
        for w_start in range(0, len(pending), 24):
            wave = pending[w_start:w_start + 24]
            lookup = {}
            for r in wave:
                rendered = tok.apply_chat_template(
                    [{'role': 'user', 'content': prompt(r['instance'], r['arm'])}],
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=r['thinking'],
                )
                r['prompt'] = rendered
                lookup[r['id']] = r
                engine.add_request(
                    r['id'],
                    rendered,
                    SamplingParams(
                        temperature=0.6, top_p=0.95, top_k=20,
                        max_tokens=r['cap'], seed=r['seed']
                    ),
                )
            while engine.has_unfinished_requests():
                for o in engine.step():
                    if not o.finished:
                        continue
                    r = lookup[o.request_id]
                    sample = o.outputs[0]
                    text = sample.text
                    final = text.split('</think>', 1)[-1] if '</think>' in text else ('' if r['thinking'] else text)
                    ok, reason, valid = grade(final, r['instance'], r['arm'])
                    ntok = len(sample.token_ids)
                    total_toks += ntok
                    completed += 1
                    cell_stats[r['cell']][0] += int(ok)
                    cell_stats[r['cell']][1] += 1
                    r.update(
                        output=text,
                        correct=ok,
                        verifier_reason=reason,
                        valid_moves=valid,
                        truncated=(sample.finish_reason == 'length'),
                        finish_reason=sample.finish_reason,
                        output_tokens=ntok,
                        elapsed_seconds=round(time.monotonic() - start, 2),
                        model=MODEL,
                        revision=REVISION,
                        gpu=gpu_name,
                        activation_dtype="float16",
                    )
                    diag = quick_diag(r)
                    r.update(diag)
                    f.write(json.dumps(r) + '\n')
                    f.flush()
                    os.fsync(f.fileno())
                    elapsed = time.monotonic() - start
                    rate = total_toks / max(1e-6, elapsed)
                    print(
                        f"[{completed:3d}/{len(pending)}] {r['id']:15s} ok={int(ok)} tok={ntok:5d} "
                        f"err={str(diag['first_illegal']):4s} loop={str(diag['loop_period']):4s} "
                        f"rate={rate:5.1f}tok/s t={elapsed/60:.1f}m",
                        flush=True,
                    )
            print("[R41-FULL] Running cell totals:", {k: f"{v[0]}/{v[1]}" for k, v in sorted(cell_stats.items())}, flush=True)

    print(f"[R41-FULL] ALL DONE in {(time.monotonic()-start)/60:.1f}m | total_toks={total_toks}", flush=True)

if __name__ == '__main__':
    main()
