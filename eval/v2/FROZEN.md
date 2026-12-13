# Freeze record

Version: v2
Frozen: 2026-12-03T12:24:23Z
Cases: 100 (70 dev / 30 holdout)
SHA-256: 2c4cfccca8aa81891e18cf65603073e2fdec4a6c510d655d0fd88eef9f5d811a
Files hashed: eval_set.json, score.py, EVAL.md
Pass threshold: 100% dev, 100% holdout

## Amendments

2026-12-03: supersedes v1 (frozen 2026-12-03T12:22:55Z, e7934f79e6834f482b08313208d5bcaf2f2580cede583af732eff03accc7a636, dev 69/70, archived under eval/v1/). One scorer fix only: _adr_from_spec no longer coerces alternatives/links with list(), so a non-list value reaches validate_adr and is reported as not-a-list. Case ids, splits, cases and thresholds identical; EVAL.md changed only in the version line.
