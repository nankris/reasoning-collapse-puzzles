# Where Qwen's Hanoi move lists fail

The saved Qwen3-8B-AWQ experiment contains 417 of 750 planned responses. At eight to ten disks, none of 137 move-list answers solved the puzzle. Corrected replay finds 133 early illegal answers (97.1%; nominal Wilson 95% CI 92.7–98.9%) and four with no final answer. Among answers with an illegal move, its median index is **five**, maximum twelve. Earlier descriptions incorrectly called the legal-prefix length the first-error index.

Relaxing the JSON envelope rescues no large-puzzle answer. Trying all six assignments of peg roles also rescues none, although it rescues nine of 25 three-disk thinking-OFF answers. Programs pass 150/150 but combine model-written recursion with interpreter execution, a different task and system.

These are exploratory observations under one output budget, not a causal exclusion of token-budget effects or evidence of general reasoning collapse. Instances are isomorphic variants. The original four registered hypotheses remain INCONCLUSIVE. Cap gates block support for two hypotheses; completing missing cells could still affect other verdicts.

- [Corrected replay and controls](replay-controls/): authoritative descriptive snapshot, all 417 grades rechecked, 336 constructive control cases, raw diagnostics, summaries and figure.
- [Frozen follow-up plan](PLAN.md): exploratory CPU rules and fresh six-disk GPU protocol.
- [Fresh transition script](colab/hanoi_transition.py): pending inference, pinned model revision and resumable output. This uses FP16 on T4 rather than the historical L4 BF16 setup.
- [Historical pilot](pilot-run/): 285 retained responses, included in the later archive.
- [Historical completion attempt](complete-run/): immutable raw archive. Its writeup, summary and old move-level interpretation are superseded by the corrected snapshot.
- [Issues](issues-found/): corrections and known limitations.

No new model generations were used for the CPU follow-up. See `replay-controls/README.md` for reproduction.
