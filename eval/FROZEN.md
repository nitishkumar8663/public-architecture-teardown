# Freeze record

Version: v3
Frozen: 2026-12-03T12:25:18Z
Cases: 100 (70 dev / 30 holdout)
SHA-256: 6543edc1b73a3bfee0a205cb6433e20df1f3c612818f6b7d1a5822b1ea6b3b9d
Files hashed: eval_set.json, score.py, EVAL.md
Pass threshold: 100% dev, 100% holdout

## Amendments

2026-12-03: supersedes v2 (frozen 2026-12-03T12:24:23Z, 2c4cfccca8aa81891e18cf65603073e2fdec4a6c510d655d0fd88eef9f5d811a, dev 70/70, holdout 28/30, archived under eval/v2/). Two wrong expectations, not code bugs: hold-bench-04 now expects total_cost_usd 0.0 because per-task costs round to six places before summing; the demo_repro scorer now checks the evidence fragment against the evidence text. Case ids, splits and thresholds identical; EVAL.md changed only in the version line.
