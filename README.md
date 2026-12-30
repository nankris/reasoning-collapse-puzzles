# Did Qwen3-8B Run Out of Tokens on Tower of Hanoi? (478 Verified Answers, 3–10 Disks)

**Short answer: No.** Across **478 verified Tower of Hanoi generations** from `Qwen/Qwen3-8B-AWQ` (`417` archived L4/vLLM traces + `61` fresh Colab T4/vLLM transition traces covering the previously missing `n = 5`, `n = 6`, and `n = 7` cliff cells), every single large-puzzle (`n = 6–10`) move-list response (`177/177`) hits the token cap—**not** because it runs out of space while solving the puzzle, but because it **gives up inside `<think>`**, closes `</think>` without computing the move list, and collapses into a repeating period-3 autoregressive loop (`[S→A, S→T, A→T]`) that breaks the rules on **Move 5**.

When asked to write a recursive Python `solve()` function instead of enumerating the move list token by token, the exact same model solves **`164/164` (`100.0%`)** across `n = 6–10` with both Thinking ON and Thinking OFF.

---

## Key Visual Findings

### 1. Complete 3–10 Disk Phase Transition (`n = 478`)
![Complete Tower of Hanoi Phase Transition on Qwen3-8B-AWQ](wave3-colab/figures/r41_transition_curve.png)

### 2. Why It Hits the 16K Token Cap: The Move-5 Wall & Autoregressive Loop Regime Shift
![Move-5 Failure Histogram and Regime Shift](wave3-colab/figures/r41_first_illegal_histogram.png)

---

## Headline Results (`n = 478` Combined Verified Answers)

All 478 raw generations (417 in `complete-run/results/confirm.jsonl` + 61 in `wave3-colab/results/r41_confirm_61.jsonl`) were re-verified with the exact same Tower of Hanoi simulator, first-illegal-move replayer, repeating-tail detector (period 1–12 over the final 60 pairs), and `<think>` surrender-phrase detector in [`wave3-colab/analyze_r41_combined.py`](wave3-colab/analyze_r41_combined.py).

| Disks (`n`) | Optimal Moves (`2^n - 1`) | Move List — Thinking ON | 95% Wilson CI | Median First Illegal Move | Loop Rate (ON Fails) | Move List — Thinking OFF | Python Program (ON + OFF) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **3** | 7 | **25/25 (100.0%)** | `[86.7%, 100.0%]` | — | `0/0` | `0/25 (0.0%)` | — |
| **4** | 15 | **25/25 (100.0%)** | `[86.7%, 100.0%]` | — | `0/0` | `0/25 (0.0%)` | — |
| **5** | 31 | **5/12 (41.7%)** | `[19.3%, 68.0%]` | **21.0** | **0/7 (0.0%)** | `0/25 (0.0%)` | — |
| **6** | 63 | **0/12 (0.0%)** | `[0.0%, 24.2%]` | **9.0** | **6/12 (50.0%)** | `0/9 (0.0%)` | **7/7 (100.0%)** |
| **7** | 127 | **0/9 (0.0%)** | `[0.0%, 29.9%]` | **7.0** | **6/9 (66.7%)** | `0/6 (0.0%)` | **7/7 (100.0%)** |
| **8** | 255 | **0/16 (0.0%)** | `[0.0%, 19.4%]` | **5.0** | **14/16 (87.5%)** | `0/25 (0.0%)` | **50/50 (100.0%)** |
| **9** | 511 | **0/25 (0.0%)** | `[0.0%, 13.3%]` | **5.0** | **22/25 (88.0%)** | `0/25 (0.0%)` | **50/50 (100.0%)** |
| **10** | 1,023 | **0/25 (0.0%)** | `[0.0%, 13.3%]` | **5.0** | **24/25 (96.0%)** | `0/25 (0.0%)` | **50/50 (100.0%)** |

### Regime Shift Across the `n = 5 → n = 6` Cliff (Thinking ON Failures)

| Complexity Regime | Failed Thinking-ON Answers | Ending in Repeating Loop | Loop Share (95% Wilson CI) | Failure Character |
|---|---:|---:|---:|---|
| **5 disks** (`31` moves) | 7 | 0 | **0.0%** `[0.0%, 35.4%]` | Genuine mid-execution state slips (median illegal move: **21.0**; e.g., move 29 of 31) |
| **6 disks** (`63` moves) | 12 | 6 | **50.0%** `[25.4%, 74.6%]` | Transition: half abort into repeating loops; half attempt partial prefixes |
| **7 disks** (`127` moves) | 9 | 6 | **66.7%** `[35.4%, 87.9%]` | Majority surrender inside `<think>` and loop to 16,384 tokens |
| **8–10 disks** (`255–1,023` moves) | 66 | 60 | **90.9%** `[81.6%, 95.8%]` | Near-universal surrender + Move-5 period-3 loop |

---

## Anatomy of Move 5: Why `134/169` Illegal Answers Break on the Exact Same Step

Across all `177` large-puzzle (`n = 6–10`) move-list generations:
- **`177 / 177` (`100.0%`)** hit the output token cap (`16,384` for Thinking ON, `3,072` for Thinking OFF).
- **`169 / 177`** emitted move pairs after `</think>` (the other `8` exhausted the budget inside `<think>` with zero final pairs).
- **`134 / 169` (`79.3%`)** made their very first illegal move on **Move 5**.
- **`133 / 134` (`99.3%`)** of those Move-5 failures ended in a repeating autoregressive loop (`117/134` exact period-3).
- **`51 / 51` (`100.0%`)** of Thinking-ON Move-5 failures contained an explicit surrender statement inside `<think>` before closing `</think>` (e.g., *"since the user is expecting the complete list, and the assistant can't generate it manually..."*).
- **`123 / 134` (`91.8%`)** shared the exact same normalized five-move prefix: **`[S→A, S→T, A→T, S→A, S→T]`**.

Why Move 5 specifically? Because the first four moves of the repeating `[S→A, S→T, A→T]` cycle happen by arithmetic accident to be legal on an empty board, and Move 5 is the very first move where the cycle collides with the Tower of Hanoi invariant:

| Move | Pair (`S` = Source, `T` = Target, `A` = Aux) | Board State After Move (`bottom → top`) | Legal? |
|---:|---|---|---|
| Start | — | `S:[n..4,3,2,1]` · `T:[]` · `A:[]` | — |
| **1** | `S → A` (Disk 1) | `S:[n..4,3,2]` · `T:[]` · `A:[1]` | Legal |
| **2** | `S → T` (Disk 2) | `S:[n..4,3]` · `T:[2]` · `A:[1]` | Legal |
| **3** | `A → T` (Disk 1) | `S:[n..4,3]` · `T:[2,1]` · `A:[]` | Legal |
| **4** | `S → A` (Disk 3) | `S:[n..4]` · `T:[2,1]` · `A:[3]` | Legal |
| **5** | `S → T` (Disk 4 onto Disk 1) | **Disk 4 > Disk 1 on Target peg** | **ILLEGAL (`larger_on_smaller`)** |

Once broken at Move 5, the model keeps emitting the 3-move cycle 2,400–4,095 times until vLLM cuts it off at `max_tokens`. That truncation looks like a "token-budget failure" in summary logs, even though 63 JSON move pairs for `n = 6` require fewer than 400 tokens—under 2.5% of the 16,384-token budget.

---

## Repository Layout

```text
reasoning-collapse-puzzles/
├── README.md                                        # This report
├── PLAN.md                                          # Frozen follow-up protocol
├── editorial/
│   └── substack_221530223_v4.md                     # Substack article draft (aligned to 478 verified traces)
├── wave3-colab/
│   ├── r41_confirm_colab.py                         # Fresh Colab T4 / vLLM continuous-batching runner
│   ├── analyze_r41_combined.py                      # Unified 478-trace verifier, forensics & chart generator
│   ├── results/
│   │   ├── r41_confirm_61.jsonl                     # 61 fresh transition traces (n=5, 6, 7, 8 + programs)
│   │   ├── combined_478_summary.json                # Initial combined cell counts
│   │   └── combined_478_verified.json               # Full 478-trace verified forensics & Wilson CIs
│   └── figures/
│       ├── r41_transition_curve.png                 # 3–10 disk transition curve with 95% Wilson CIs
│       └── r41_first_illegal_histogram.png          # Move-5 wall + n=5→10 loop regime shift
├── replay-controls/                                 # Re-verified 417 archived responses + 336 peg/JSON controls
├── complete-run/                                    # Immutable archived L4/vLLM raw traces (417 responses)
├── pilot-run/                                       # Historical pilot responses (285 responses)
└── issues-found/                                    # Audit log of historical off-by-one fix & limitations
```

---

## Reproducing the Analysis & GPU Run

### 1. Re-verify all 478 traces and regenerate both figures locally (CPU, ~2 seconds)
```bash
python wave3-colab/analyze_r41_combined.py
```
Outputs `wave3-colab/results/combined_478_verified.json` and both PNG figures in `wave3-colab/figures/`.

### 2. Re-run the fresh transition sweep on Colab GPU (T4/L4, vLLM + `Qwen/Qwen3-8B-AWQ`)
```bash
pip install vllm transformers
python wave3-colab/r41_confirm_colab.py
```
Pinned model revision: `Qwen/Qwen3-8B-AWQ@4da05a8edb55c6046cce958586c33b61da07bb79`, `temperature=0.6`, `top_p=0.95`, `top_k=20`, `max_tokens=16384` (Thinking ON) / `3072` (Thinking OFF).

---

## Scope & Limitations

- **Single model family & quantization:** All 478 responses come from `Qwen/Qwen3-8B-AWQ` (`float16` activations on T4 for the 61 fresh traces; `bfloat16` on L4 for the 417 archived traces). Frontier closed models and unquantized larger weights may shift the cliff disk count upward.
- **Unbalanced transition sample sizes:** The `n = 5`, `n = 6`, and `n = 7` Thinking-ON move-list cells have `n = 12`, `12`, and `9` responses respectively (vs. `25` at `n = 3, 4, 9, 10`). Even at `n = 12`, the Wilson 95% upper bound at `n = 6` (`24.2%`) is cleanly separated from `n = 4` (`[86.7%, 100.0%]`).
- **Programs vs. Move Lists are different systems:** `164/164` program accuracy proves the model knows the exact recursive algorithm—not that it can maintain multi-step board state in autoregressive token space without an external interpreter.
- **Controls already verified in `replay-controls/`:** Relaxing the JSON wrapper rescues `0` large-puzzle answers, and permuting all 6 peg-role assignments rescues `0` large-puzzle answers (though it rescues `9/25` Thinking-OFF 3-disk answers).
