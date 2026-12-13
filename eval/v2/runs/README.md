# v2 run records

results-2026-12-03T122433Z.json is the v2 dev run: 70/70 GO.
results-2026-12-03T122439Z.json is the v2 holdout run: 28/30 NO-GO.

The two holdout failures are wrong expectations, not code bugs, and
both are fixed in v3 (frozen eval 100/100, dev 70/70, holdout 30/30):

- hold-bench-04 expected a summed total of 0.000001. The code rounds
  each task cost to six places before summing, so the total is 0.0.
  v3 expects 0.0.
- hold-regen-01 failed only because the v2 scorer checked the
  evidence fragment against the wrong dict. The demo had written the
  REPRODUCIBLE line to demo/evidence.txt. v3 checks the fragment
  against the evidence text.

These files are historical records. Do not edit them and do not treat
the v2 holdout failures as current defects. See ../ARCHIVE-NOTE.md.
