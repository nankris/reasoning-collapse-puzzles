# Replay indexing, verifier agreement and scope of inference

## What and evidence
The old move analysis reported the legal-prefix length as the first illegal move index. Its simulator also accepted same-peg moves, unlike the original verifier. The immutable archive contains 417 responses; the corrected `replay-controls/results/per_response.jsonl` agrees with all original pass/fail grades. Among 137 large-puzzle move answers, 133 have an illegal move, with median first-error index 5 and maximum 12; four have no final answer. All 133 satisfy the frozen exploratory early-error threshold. The prior median-four/max-eleven wording was off by one.

## Impact and fix
Use `replay-controls/` as the current descriptive publication snapshot. It imports the original verifier, preserves label case, rejects same-peg moves, and separates no-answer cases. All 336 deterministic control cases pass. JSON-envelope relaxation and all six peg-role assignments rescue zero large answers. Neither analysis is a causal intervention on token budget; historical claims excluding budget effects were too strong. Historical results are preserved rather than silently edited.

## Registered verdict logic
The cap gates prevent support for H2/H3. They do not make every possible future verdict immutable: H1 could be disproven, changing the combined pattern verdict, and H4 could resolve. The older issue about a permanently locked verdict overstates this. Reapplying the original analysis to all 417 current records still yields four INCONCLUSIVE results (`replay-controls/results/hypothesis_results.json`).

## Status
Corrected in the current root README and article. Historical writeups and the old move-level addendum remain archival and contain superseded interpretations. New six-disk inference is specified, not run.
