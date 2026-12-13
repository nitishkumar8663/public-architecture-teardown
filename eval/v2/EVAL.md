# Frozen eval: Public Architecture Teardown

## Version 2 (current)

FROZEN by evalkit (see FROZEN.md for the hash and date). 100 cases:
70 dev, 30 holdout.

Do not edit after freezing: any change to the cases, the scorer, or
the pass thresholds invalidates the result. If a case is found broken
(ambiguous setup, wrong expected value), record a dated freeze
amendment in FROZEN.md BEFORE the holdout run, with the reason. The
holdout runs once, and a holdout failure is reported, not tuned away.
Dev is for tuning.

## What this proves

The whole toolkit, in-process and deterministic: ADR validation (every
field, every status, links that resolve and links that do not, all
problems at once, render and template output, dict round trip), cost
arithmetic (exact known-input costs, per-task and per-success figures,
token reference pricing, custom rates, the local-vs-cloud comparison
including the zero-local-cost ratio, every validation error), benchmark
reproducibility (same inputs twice give byte-identical canonical
reports, totals, expected-failure semantics, tuple and bool return
shapes, empty benchmarks, text rendering, sorted-key serialisation,
no timestamps or paths in reports), diagram generation (flowchart and
state diagrams, ASCII listing, id sanitisation, label fallback, every
invalid topology rejected, validate listing every problem at once),
and teardown regeneration (re-rendering reproduces the committed
teardown files byte for byte, the README table matches the measured
timings at 624 tests in total, every teardown has all five sections
and a generated Mermaid diagram, the cost anchors match the measured
suite timings, and the demo runs and reproduces its benchmark).

## What this does not prove

The demo's measured wall times are live measurements: the eval checks
the demo exits 0, prints its PASS line, and reproduces its
deterministic benchmark, not the exact durations, which vary run to
run. There is no model in this project: every decision is validation,
arithmetic and generation, in Python.

## Cases

100 cases in `eval_set.json`: 70 dev, 30 holdout. Each case names an
operation and the exact result the code must produce. `kind` names the
behavior the case proves.

| kind | dev | holdout | what it proves |
|---|---|---|---|
| adr | 22 | 9 | valid ADR, all five statuses, render fragments, blank and custom template, dict round trip, links resolving and dangling, bad ids, missing or blank fields, bad status, empty and non-list alternatives, non-list and empty links, all problems at once, non-ADR input, render of a broken ADR raising, unicode title |
| cost | 20 | 8 | exact arithmetic at several rates, zero wall time, breakdown sums and order, per-task and per-success figures including the None cases, token reference price, to_dict rounding, empty steps, local-vs-cloud comparison and its note, every validation error, zero rate |
| bench | 12 | 5 | byte-identical reports from identical inputs, totals, expected-failure semantics both ways, tuple and bool shapes, empty benchmark, text rendering, sorted-key serialisation, no timestamps or paths, seed carried and deterministic, totals stable across seeds, cost rounding |
| diagram | 11 | 5 | flowchart and state Mermaid, ASCII listing, unknown source and target, duplicate ids, bad kind, id sanitisation for spaces, hyphens and leading digits, label fallback to id, role display, validate listing problems, star node as the start marker |
| regen | 5 | 3 | re-rendering reproduces all 11 committed teardowns byte for byte, README table matches measured timings (624 tests), all five sections in every teardown, demo exit 0 with its PASS line, cost anchors for the first and last teardowns, demo benchmark reproducing, Mermaid in every teardown |

## Pass threshold

100% dev, 100% holdout. A case that produces a different value, a
different error, or a different step outcome fails.
