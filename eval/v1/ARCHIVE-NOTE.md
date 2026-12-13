# v1 archive note

v1 (frozen 2026-12-03T12:22:55Z, SHA-256
e7934f79e6834f482b08313208d5bcaf2f2580cede583af732eff03accc7a636)
is superseded by v2. Its dev run was 69/70: dev-adr-18 failed because
the v1 scorer coerced the alternatives value with list(), turning the
string "not a list" into a list of characters, so validate_adr reported
"alternatives must be non-empty strings" instead of "alternatives must
be a list". The case expectation was right and the code was right; the
scorer was wrong.

v2 differs from v1 only in score.py: _adr_from_spec now passes
alternatives and links through uncoerced, so a non-list value reaches
validate_adr. Case ids, splits, cases and thresholds are identical;
EVAL.md changed only in the version line. No case was added, removed
or rescoped.

The files in this directory are the original frozen v1 bytes, unedited,
so evalkit verify on this directory still passes against the v1 hash
in the archived FROZEN.md. The v1 FROZEN.md record was left untouched.
