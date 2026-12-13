# v2 archive note

v2 (frozen 2026-12-03T12:24:23Z, SHA-256
2c4cfccca8aa81891e18cf65603073e2fdec4a6c510d655d0fd88eef9f5d811a)
is superseded by v3. Its dev run was 70/70 GO; its holdout run was
28/30 NO-GO on two wrong expectations, not code bugs:

1. hold-bench-04 expected total_cost_usd 0.000001 for two tasks
   costing 0.0000004 each. The code rounds each task cost to six
   places in TaskResult.to_dict before run_benchmark sums them, so
   each contributes 0.0 and the total is 0.0. The expectation was
   wrong; v3 expects 0.0 and the case now pins that rounding order.

2. hold-regen-01 failed only because the v2 scorer checked the
   evidence_contains fragment against the wrong dict (the got dict
   has no evidence key). The demo had run and evidence.txt does
   contain the REPRODUCIBLE line with two equal hashes. v3 checks
   the fragment against the evidence text, as the demo op already
   does.

v3 differs from v2 in generate_cases.py (one expected value plus
its note), score.py (the demo_repro check), and the EVAL.md version
line. Case ids, splits and thresholds are identical. No case was
added, removed or rescoped.

The files in this directory are the original frozen v2 bytes, unedited,
so evalkit verify on this directory still passes against the v2 hash
in the archived FROZEN.md. The v2 FROZEN.md record was left untouched.
