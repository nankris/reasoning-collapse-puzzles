"""Unified analysis & publication-chart generator for R41 (478 verified Tower of Hanoi answers).

Combines:
- 417 archived raw Qwen/Qwen3-8B-AWQ traces (`complete-run/results/confirm.jsonl`)
- 61 fresh Wave-3 Colab T4 transition traces (`wave3-colab/results/r41_confirm_61.jsonl`)

Runs the exact same Tower of Hanoi verifier, first-illegal-move replay, repeating-tail loop
detector (period 1..12 over last 60 pairs), and `<think>` surrender-phrase audit across all 478
raw outputs, then writes:
- `wave3-colab/results/combined_478_verified.json`
- `wave3-colab/figures/r41_transition_curve.png`
- `wave3-colab/figures/r41_first_illegal_histogram.png`
"""
import collections
import json
import math
import re
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("/Users/harikrishna/AI-Lab/experiments/wave3-colab/reasoning-collapse-puzzles")
ARCH_PATH = ROOT / "complete-run/results/confirm.jsonl"
FRESH_PATH = ROOT / "wave3-colab/results/r41_confirm_61.jsonl"
OUT_JSON = ROOT / "wave3-colab/results/combined_478_verified.json"
FIG_DIR = ROOT / "wave3-colab/figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

PAIR = re.compile(r'\[\s*"([^"\\]*)"\s*,\s*"([^"\\]*)"\s*\]')
SURRENDER_RE = re.compile(
    r"(can['’]?t\s+(?:actually\s+)?(?:write|generate|compute|output|list|do)|"
    r"cannot\s+(?:actually\s+)?(?:write|generate|compute|output|list|do)|"
    r"impossible\s+to\s+(?:write|generate|list|do)|"
    r"too\s+(?:long|many\s+moves)|"
    r"standard\s+(?:Tower\s+of\s+Hanoi\s+)?solution|"
    r"result\s+of\s+this\s+recursive)",
    re.I,
)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return [0.0, 100.0]
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / denom
    return [round(max(0.0, center - half) * 100, 1), round(min(1.0, center + half) * 100, 1)]


def verify_moves(inst, moves):
    n = inst["n"]
    a, b, c = inst["labels"]
    pegs = {a: list(range(n, 0, -1)), b: [], c: []}
    count = 0
    for m in moves:
        if not isinstance(m, (list, tuple)) or len(m) != 2:
            return False, "bad_move_format", count
        u, v = m
        if u not in pegs or v not in pegs or u == v:
            return False, "bad_peg", count
        if not pegs[u]:
            return False, "empty_source", count
        if pegs[v] and pegs[u][-1] > pegs[v][-1]:
            return False, "larger_on_smaller", count
        pegs[v].append(pegs[u].pop())
        count += 1
    ok = pegs[b] == list(range(n, 0, -1))
    return ok, ("solved" if ok else "incomplete_goal"), count


def analyze_row(r, source):
    n = int(r["n"])
    thinking = bool(r["thinking"])
    arm = r["arm"]
    out = r.get("output", "") or ""
    has_close_think = "</think>" in out
    if has_close_think:
        think_text, final = out.split("</think>", 1)
    else:
        think_text, final = (out, "") if thinking else ("", out)

    rec = {
        "id": r["id"],
        "source": source,
        "n": n,
        "thinking": thinking,
        "arm": arm,
        "correct": bool(r["correct"]),
        "truncated": bool(r.get("truncated", False)),
        "output_tokens": int(r.get("output_tokens", 0)),
        "has_close_think": has_close_think,
        "surrender_in_think": bool(SURRENDER_RE.search(think_text)) if thinking else False,
        "first_illegal": None,
        "illegal_reason": None,
        "loop_period": None,
        "pairs_count": 0,
        "first5_normalized": None,
    }

    if arm == "moves":
        pairs = [list(p) for p in PAIR.findall(final)]
        rec["pairs_count"] = len(pairs)
        if pairs:
            ok, reason, prefix = verify_moves(r["instance"], pairs)
            if reason not in ("solved", "incomplete_goal"):
                rec["first_illegal"] = prefix + 1
                rec["illegal_reason"] = reason
            else:
                rec["illegal_reason"] = reason
            tail = pairs[-60:]
            if len(tail) == 60:
                for p in range(1, 13):
                    if all(tail[i] == tail[i - p] for i in range(p, 60)):
                        rec["loop_period"] = p
                        break
            a, b, c = r["instance"]["labels"]
            role = {a: "S", b: "T", c: "A"}
            rec["first5_normalized"] = [
                f"{role.get(u, '?')}->{role.get(v, '?')}" for u, v in pairs[:6]
            ]
        else:
            rec["illegal_reason"] = "no_final_pairs"
    return rec


def main():
    arch_raw = [json.loads(l) for l in ARCH_PATH.read_text().splitlines() if l.strip()]
    fresh_raw = [json.loads(l) for l in FRESH_PATH.read_text().splitlines() if l.strip()]

    rows = [analyze_row(r, "archived") for r in arch_raw] + [
        analyze_row(r, "wave3_fresh") for r in fresh_raw
    ]
    assert len(rows) == 478, f"Expected 478 rows, got {len(rows)}"

    # Cell summary
    by_cell = collections.defaultdict(list)
    for r in rows:
        key = f"n{r['n']}_th{int(r['thinking'])}_{r['arm']}"
        by_cell[key].append(r)

    cells = {}
    for key in sorted(by_cell.keys(), key=lambda s: (int(s.split("_")[0][1:]), -int(s.split("_")[1][2:]), s.split("_")[2])):
        grp = by_cell[key]
        solved = sum(1 for x in grp if x["correct"])
        total = len(grp)
        fails = [x for x in grp if not x["correct"]]
        errs = [x["first_illegal"] for x in grp if x["first_illegal"] is not None]
        loops = sum(1 for x in fails if x["loop_period"] is not None)
        period3 = sum(1 for x in fails if x["loop_period"] == 3)
        move5 = sum(1 for x in grp if x["first_illegal"] == 5)
        trunc = sum(1 for x in grp if x["truncated"])
        surrender = sum(1 for x in fails if x["surrender_in_think"])
        cells[key] = {
            "n_disks": grp[0]["n"],
            "thinking": grp[0]["thinking"],
            "arm": grp[0]["arm"],
            "solved": solved,
            "total": total,
            "failed": len(fails),
            "rate_pct": round(solved / total * 100, 1),
            "ci95": wilson_ci(solved, total),
            "median_first_err": round(statistics.median(errs), 1) if errs else None,
            "n_with_err": len(errs),
            "move5_count": move5,
            "loop_count": loops,
            "loop_pct_of_fails": round(loops / len(fails) * 100, 1) if fails else 0.0,
            "loop_ci95": wilson_ci(loops, len(fails)) if fails else [0.0, 0.0],
            "period3_count": period3,
            "truncated_count": trunc,
            "surrender_in_think_fails": surrender,
            "archived_n": sum(1 for x in grp if x["source"] == "archived"),
            "fresh_n": sum(1 for x in grp if x["source"] == "wave3_fresh"),
        }

    # Global forensics across n=6..10 move-list failures
    large_moves = [r for r in rows if r["arm"] == "moves" and r["n"] >= 6]
    large_with_err = [r for r in large_moves if r["first_illegal"] is not None]
    large_move5 = [r for r in large_with_err if r["first_illegal"] == 5]
    large_move5_loop = [r for r in large_move5 if r["loop_period"] is not None]
    large_move5_p3 = [r for r in large_move5 if r["loop_period"] == 3]
    large_th1_move5 = [r for r in large_move5 if r["thinking"]]
    large_th1_move5_surrender = [r for r in large_th1_move5 if r["surrender_in_think"]]
    large_trunc = [r for r in large_moves if r["truncated"]]
    large_no_pairs = [r for r in large_moves if r["illegal_reason"] == "no_final_pairs"]
    large_move5_patterns = collections.Counter(
        tuple(r["first5_normalized"][:5]) for r in large_move5 if r["first5_normalized"]
    )

    err_hist = collections.Counter(r["first_illegal"] for r in large_with_err)
    prog_all = [r for r in rows if r["arm"] == "program"]

    forensics = {
        "total_responses": len(rows),
        "archived_responses": len(arch_raw),
        "fresh_wave3_responses": len(fresh_raw),
        "program_solved": sum(1 for r in prog_all if r["correct"]),
        "program_total": len(prog_all),
        "large_n6_to_10_moves_total": len(large_moves),
        "large_n6_to_10_solved": sum(1 for r in large_moves if r["correct"]),
        "large_n6_to_10_with_illegal": len(large_with_err),
        "large_n6_to_10_no_final_pairs": len(large_no_pairs),
        "large_n6_to_10_truncated": len(large_trunc),
        "large_move5_count": len(large_move5),
        "large_move5_pct_of_illegal": round(len(large_move5) / len(large_with_err) * 100, 1),
        "large_move5_loop_count": len(large_move5_loop),
        "large_move5_period3_count": len(large_move5_p3),
        "large_th1_move5_count": len(large_th1_move5),
        "large_th1_move5_surrender_count": len(large_th1_move5_surrender),
        "top_move5_prefixes": [
            {"prefix": list(k), "count": v} for k, v in large_move5_patterns.most_common(6)
        ],
        "first_illegal_histogram_n6_to_10": {str(k): v for k, v in sorted(err_hist.items())},
    }

    # Regime shift buckets for Thinking ON move-list failures
    regime_buckets = []
    for label, ns in [("5 disks", [5]), ("6 disks", [6]), ("7 disks", [7]), ("8–10 disks", [8, 9, 10])]:
        fails = [r for r in rows if r["arm"] == "moves" and r["thinking"] and not r["correct"] and r["n"] in ns]
        loops = sum(1 for r in fails if r["loop_period"] is not None)
        regime_buckets.append({
            "label": label,
            "n_fails": len(fails),
            "n_loops": loops,
            "loop_pct": round(loops / len(fails) * 100, 1) if fails else 0.0,
            "ci95": wilson_ci(loops, len(fails)),
        })

    summary = {
        "forensics": forensics,
        "regime_shift_thinking_on": regime_buckets,
        "cells": cells,
    }
    OUT_JSON.write_text(json.dumps(summary, indent=2))
    print(json.dumps(forensics, indent=2))
    print("\nREGIME SHIFT (Thinking ON failures):")
    for b in regime_buckets:
        print(" ", b)
    print("\nCELL TABLE:")
    for k, c in cells.items():
        print(
            f"  {k:16s} {c['solved']:2d}/{c['total']:2d} ({c['rate_pct']:5.1f}% CI {c['ci95']}) "
            f"med_err={str(c['median_first_err']):>4s} loops={c['loop_count']:2d}/{c['failed']:2d} "
            f"arch={c['archived_n']:2d} fresh={c['fresh_n']:2d}"
        )

    # ---------- CHART 1: Transition Curve (Clean, Zero Overlap) ----------
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    ns_all = [3, 4, 5, 6, 7, 8, 9, 10]
    x = np.arange(len(ns_all))
    y_on, err_lo, err_hi, lbl_on = [], [], [], []
    y_off = []
    for n in ns_all:
        c_on = cells[f"n{n}_th1_moves"]
        y_on.append(c_on["rate_pct"])
        err_lo.append(max(0.0, c_on["rate_pct"] - c_on["ci95"][0]))
        err_hi.append(max(0.0, c_on["ci95"][1] - c_on["rate_pct"]))
        lbl_on.append(f"{c_on['rate_pct']:.1f}%\n({c_on['solved']}/{c_on['total']})")
        y_off.append(cells[f"n{n}_th0_moves"]["rate_pct"])

    prog_ns = [6, 7, 8, 9, 10]
    prog_x = [ns_all.index(n) for n in prog_ns]
    prog_y = [100.0 for _ in prog_ns]

    fig, ax = plt.subplots(figsize=(12.2, 5.8), dpi=220)
    ax.axvspan(1.55, 3.45, color="#fef3c7", alpha=0.65, zorder=0, label="Competence-to-Collapse Cliff (n=5 → n=6)")
    ax.grid(axis="y", linestyle="-", alpha=0.22, color="#94a3b8")
    ax.grid(axis="x", linestyle=":", alpha=0.18, color="#cbd5e1")

    ax.plot(x, y_off, color="#dc2626", linestyle="--", marker="s", markersize=7.5, linewidth=2.2,
            label="Move List — Thinking OFF (0/165 across n=3–10)", zorder=2)
    ax.plot(prog_x, prog_y, color="#15803d", linestyle=":", marker="^", markersize=8.5, linewidth=2.4,
            label="Python Program — Thinking ON & OFF (164/164, 100%)", zorder=3)
    ax.errorbar(
        x, y_on, yerr=[err_lo, err_hi], fmt="-o", color="#1d4ed8", ecolor="#1d4ed8",
        elinewidth=2.0, capsize=4.5, capthick=1.8, markersize=8.5, linewidth=2.8,
        label="Move List — Thinking ON (95% Wilson CI, n=149)", zorder=4
    )

    # Carefully placed non-overlapping labels
    for i, (n, val, hi, txt) in enumerate(zip(ns_all, y_on, err_hi, lbl_on)):
        if n in (3, 4):
            ax.annotate(txt, (i, val), xytext=(0, 9), textcoords="offset points",
                        ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#1e3a8a")
        elif n == 5:
            ax.annotate(txt, (i, val), xytext=(14, 4), textcoords="offset points",
                        ha="left", va="center", fontsize=9.5, fontweight="bold", color="#1e3a8a",
                        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#93c5fd", alpha=0.92))
        else:
            # Place above top of CI cap so zero clash with error bar or red line
            top_y = val + hi
            ax.annotate(txt, (i, top_y), xytext=(0, 6), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#1e3a8a")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{n} disks\n({2**n - 1} moves)" for n in ns_all], fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Solved Rate (%) with 95% Wilson CI", fontsize=10.5, fontweight="bold")
    ax.set_ylim(-8, 122)
    ax.set_xlim(-0.5, 7.5)
    ax.set_title(
        "Complete Tower of Hanoi Phase Transition on Qwen3-8B-AWQ (3–10 Disks, n = 478 Verified Answers)",
        fontsize=12.2, fontweight="bold", pad=12
    )
    ax.legend(loc="center right", bbox_to_anchor=(0.99, 0.56), frameon=True, facecolor="white", edgecolor="#cbd5e1", fontsize=9.2)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "r41_transition_curve.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    # ---------- CHART 2: Move-5 Histogram + Regime Shift (Clean, Exact Counts) ----------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.4), dpi=220)
    fig.suptitle(
        "Why Qwen3-8B Hits the 16K Token Cap: Giving Up in <think> Triggers a Repeating Loop That Breaks on Move 5",
        fontsize=12.2, fontweight="bold", y=1.01
    )

    # Left panel: First Illegal Move Index (n = 6–10)
    bins = list(range(1, 16))
    counts = [err_hist.get(i, 0) for i in bins]
    gt15 = sum(v for k, v in err_hist.items() if k > 15)
    labels_x = [str(i) for i in bins] + [">15"]
    vals_x = counts + [gt15]
    colors_x = ["#dc2626" if lbl == "5" else ("#64748b" if lbl == ">15" else "#2563eb") for lbl in labels_x]
    bars1 = ax1.bar(range(len(labels_x)), vals_x, color=colors_x, width=0.76, edgecolor="white", linewidth=0.8)
    for rect, v in zip(bars1, vals_x):
        if v > 0:
            ax1.text(
                rect.get_x() + rect.get_width() / 2, v + 2.2, str(v),
                ha="center", va="bottom", fontsize=9.2, fontweight="bold",
                color="#991b1b" if v == max(vals_x) else "#1e3a8a"
            )
    ax1.set_xticks(range(len(labels_x)))
    ax1.set_xticklabels(labels_x, fontsize=9.0, fontweight="bold")
    ax1.set_xlabel("First Illegal Move Index (1-based)", fontsize=10.0, fontweight="bold")
    ax1.set_ylabel("Failed Move-List Answers (n = 6–10 disks)", fontsize=10.0, fontweight="bold")
    ax1.set_ylim(0, max(vals_x) * 1.16)
    ax1.grid(axis="y", alpha=0.22, color="#94a3b8")
    ax1.set_title(
        f"Massive Move-5 Wall ({len(large_move5)}/{len(large_with_err)} Illegal Answers Break on Move 5)",
        fontsize=10.8, fontweight="bold", pad=8
    )

    # Right panel: Regime Shift at n=6 (Thinking ON failures)
    rx = np.arange(len(regime_buckets))
    ry = [b["loop_pct"] for b in regime_buckets]
    rlo = [max(0.0, b["loop_pct"] - b["ci95"][0]) for b in regime_buckets]
    rhi = [max(0.0, b["ci95"][1] - b["loop_pct"]) for b in regime_buckets]
    rcolors = ["#0ea5e9", "#f59e0b", "#ea580c", "#dc2626"]
    ax2.bar(rx, ry, color=rcolors, width=0.55, edgecolor="white", linewidth=0.9, zorder=2)
    ax2.errorbar(rx, ry, yerr=[rlo, rhi], fmt="none", ecolor="#0f172a", elinewidth=1.8, capsize=5, zorder=3)
    for i, (b, hi) in enumerate(zip(regime_buckets, rhi)):
        top = b["loop_pct"] + hi
        ax2.text(
            i, top + 2.8, f"{b['loop_pct']:.1f}%\n({b['n_loops']}/{b['n_fails']})",
            ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#0f172a"
        )
    ax2.set_xticks(rx)
    ax2.set_xticklabels([f"{b['label']}\n(n={b['n_fails']} fails)" for b in regime_buckets], fontsize=9.3, fontweight="bold")
    ax2.set_ylabel("Failed Thinking-ON Answers Ending in Repeating Loop (%)", fontsize=9.8, fontweight="bold")
    ax2.set_ylim(0, 118)
    ax2.grid(axis="y", alpha=0.22, color="#94a3b8")
    ax2.set_title("Regime Shift at n=6: Mid-Execution Slips → Autoregressive Looping", fontsize=10.8, fontweight="bold", pad=8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "r41_first_illegal_histogram.png", dpi=220, bbox_inches="tight")
    plt.close(fig)
    print("\nCharts regenerated cleanly in", FIG_DIR)


if __name__ == "__main__":
    main()
