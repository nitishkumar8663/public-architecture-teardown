"""Generate the 11 project teardowns in teardowns/.

Every teardown is rendered from declared data in this file using the
``teardown`` toolkit itself: ADRs are validated (links must resolve to
real project paths), diagrams are generated from declared topologies,
and cost figures are computed from the *measured* test-suite timings
in demo/measured_timings.json - never typed in by hand.

Re-run after any project changes:

    python demo/generate_teardowns.py

The cost anchor in every teardown is the same measured quantity: the
project's full test suite, run on the Spark on 2026-11-20
(``python -m unittest discover -s tests``), priced at the stated
$0.50/GPU-hour assumption. Per-task figures derived from it are
labelled estimates; nothing else in the cost section is a measured
number.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECTS = ROOT.parent

sys.path.insert(0, str(ROOT))

from teardown import (  # noqa: E402
    ADR,
    Edge,
    Node,
    PriceTable,
    StepUsage,
    Topology,
    analyse_task,
    render_adr,
    render_mermaid,
    validate_adr,
)

PRICES = PriceTable()  # $0.50/GPU-hour, stated assumption
OUT_DIR = ROOT / "teardowns"

# ---------------------------------------------------------------- data

# Each entry: number, directory, title, one-paragraph summary, ADR
# fields, topology, canonical task, benchmark note, limits, verdict.
TEARDOWNS = [
    dict(
        num=1, dir="project-01-durable-agent-state-machine",
        title="Durable Agent State Machine",
        summary=(
            "A DAG workflow runner that checkpoints after every state "
            "change, so a SIGKILL at any moment loses no completed work "
            "and re-executes nothing that finished. Steps run "
            "sequentially in dependency order; each failure is retried "
            "with exponential backoff up to a budget, then the run fails "
            "and can be resumed from the checkpoint. The demo proves it "
            "with a real SIGKILL mid-step: fetch ran once, the "
            "interrupted step ran twice, report.txt exists."
        ),
        adr=dict(
            id="ADR-001",
            title="Checkpoint after every state change, atomically",
            status="accepted",
            context=(
                "Long agent workflows run for minutes to hours on one "
                "machine. A crash mid-run must never lose completed work, "
                "silently re-execute a finished step, or leave a torn "
                "checkpoint file."
            ),
            decision=(
                "Checkpoint after every state change (step started, "
                "succeeded, failed, retried), with atomic writes: temp "
                "file + fsync + os.replace + directory fsync. Every "
                "event is also appended to a fsynced JSONL ledger."
            ),
            consequences=(
                "Resume skips completed steps and re-runs only running / "
                "failed ones; the ledger makes every attempt "
                "inspectable. Each checkpoint pays a fsync, and step "
                "results must be JSON-serialisable."
            ),
            alternatives=[
                "Checkpoint only at step end - loses in-flight work on crash.",
                "In-memory state only - nothing survives a SIGKILL.",
                "A workflow engine (Temporal / LangGraph) - a service and "
                "a dependency for a single-machine library.",
            ],
        ),
        topology=Topology(
            name="p1-workflow", kind="flowchart",
            nodes=[
                dict(id="fetch", label="fetch"),
                dict(id="enrich", label="enrich (flaky, retries)"),
                dict(id="analyze", label="analyze (slow)"),
                dict(id="report", label="report"),
                dict(id="done", label="completed"),
            ],
            edges=[
                dict(source="fetch", target="enrich"),
                dict(source="enrich", target="analyze"),
                dict(source="analyze", target="report"),
                dict(source="report", target="done"),
                dict(source="enrich", target="enrich", label="retry with backoff"),
                dict(source="analyze", target="analyze", label="resume after crash"),
            ],
        ),
        canonical_task=(
            "One durable workflow run: the 4-step demo pipeline "
            "(fetch -> enrich -> analyze -> report), including a crash "
            "and resume."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - checkpoint "
            "write/restore, corrupt/missing checkpoints, torn ledger "
            "lines, DAG ordering/cycles, retry backoff and exhaustion, "
            "and resume-after-crash including a real SIGKILL test. "
            "Demo: ``python demo/crash_demo.py`` (writes "
            "``demo/evidence.txt``)."
        ),
        limits=(
            "Steps run sequentially - the DAG decides order, not "
            "concurrency. No step timeouts, no distributed locking, no "
            "multi-process runs. Step results must be JSON-serialisable."
        ),
        verdict=(
            "The honest core of the set: durability is a property of the "
            "write path, not of the model. Every later project that "
            "needs resume (the Async HITL Gate, the Self-Healing ReAct Loop) "
            "reuses this shape "
            "instead of reinventing it."
        ),
    ),
    dict(
        num=2, dir="project-02-raw-mcp-tool-server",
        title="Raw MCP Tool Server",
        summary=(
            "A hand-rolled JSON-RPC 2.0 / MCP server over stdio: the "
            "initialize handshake, tools/list dynamic discovery, "
            "tools/call with hand-written JSON-Schema validation, and "
            "scoped permissions (read / write / admin). Five tools expose "
            "the Spark's real memory and dispatcher services, each "
            "answering live or from an in-memory stub with the backend "
            "named in the result. Observed 2026-11-20: the dispatcher "
            "answered live, the memory service was down so its tools "
            "answered from the stub."
        ),
        adr=dict(
            id="ADR-002",
            title="Hand-roll JSON-RPC and validation; no MCP SDK, no Pydantic",
            status="accepted",
            context=(
                "The project must demonstrate protocol-level understanding, "
                "and neither the MCP SDK nor Pydantic is installed on the "
                "Spark - installing new packages for a protocol exercise "
                "would hide the protocol behind someone else's code."
            ),
            decision=(
                "Implement JSON-RPC 2.0 framing, the MCP lifecycle, and a "
                "JSON-Schema validator by hand in stdlib Python. Scopes "
                "are a server extension declared in initialize params."
            ),
            consequences=(
                "Every error code and validation failure is visible in "
                "this repo's code; a spec-strict client that omits scopes "
                "simply gets read-only. Per-call stub fallback can mask "
                "an outage - callers must read the \"backend\" field."
            ),
            alternatives=[
                "Use the official MCP SDK - faster, but the protocol "
                "knowledge the project exists to show would be imported.",
                "pip-install Pydantic - rejected; the Spark installs "
                "nothing new for this project.",
            ],
        ),
        topology=Topology(
            name="p2-mcp", kind="flowchart",
            nodes=[
                dict(id="client", label="MCP client"),
                dict(id="server", label="spark-raw-mcp server"),
                dict(id="init", label="initialize + scopes"),
                dict(id="list", label="tools/list"),
                dict(id="call", label="tools/call"),
                dict(id="scope", label="scope check"),
                dict(id="validate", label="JSON-Schema validation"),
                dict(id="backend", label="live service or stub"),
            ],
            edges=[
                dict(source="client", target="server"),
                dict(source="server", target="init"),
                dict(source="init", target="list"),
                dict(source="list", target="call"),
                dict(source="call", target="scope"),
                dict(source="scope", target="validate", label="scope ok"),
                dict(source="validate", target="backend", label="args valid"),
                dict(source="backend", target="client", label="result + backend field"),
            ],
        ),
        canonical_task=(
            "One MCP session: initialize, tools/list, and one tools/call "
            "against a Spark service."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - framing, "
            "validator, lifecycle and version negotiation, discovery and "
            "calls, permissions, robustness (garbage frames, failing "
            "tools, EOF). Demo: ``python demo/lifecycle_demo.py`` "
            "(live + stub phases, writes ``demo/evidence.txt``)."
        ),
        limits=(
            "Tools only - no resources/ or prompts/, no pagination, no "
            "listChanged notifications, no sampling/roots/elicitation. "
            "One client, one session per process."
        ),
        verdict=(
            "The clearest 'understand it at the protocol level' entry in "
            "the set. Its honest trade is the stub fallback: availability "
            "bought with a field the caller must remember to read."
        ),
    ),
    dict(
        num=3, dir="project-03-computer-use-gui-agent",
        title="Computer-Use GUI Agent",
        summary=(
            "Automates software with no API: parse the DOM into a "
            "queryable element tree, rank the target control, re-verify "
            "its coordinates immediately before the click, click with a "
            "real mouse event (never el.click()), then re-read the DOM "
            "and prove the expected state is present, with a stdlib PNG "
            "diff as visible-effect evidence. A plan language (goto / "
            "find / click / type / wait_for / verify / screenshot / diff) "
            "runs steps with per-step verification; a failed verification "
            "stops the run. The bridge launches its own headless Chromium "
            "with a throwaway profile - never the signed-in one."
        ),
        adr=dict(
            id="ADR-003",
            title="Real mouse clicks only; verify on the page after every action",
            status="accepted",
            context=(
                "The Spark's own automation history has two hard lessons: "
                "el.click() on an X menu item silently did nothing, and a "
                "running script is not proof a post landed. A GUI agent "
                "that trusts its own calls instead of the page will report "
                "success for actions that never happened."
            ),
            decision=(
                "Every action is a real mouse event at the centre of the "
                "element's bounding box, preceded by a staleness and "
                "occlusion check, and followed by a fresh DOM snapshot "
                "that must contain the expected element/state - plus a "
                "screenshot diff proving a visible effect."
            ),
            consequences=(
                "Clicks are slower and the agent refuses when the page "
                "moves under the cursor, but a reported success means the "
                "page actually changed. No el.click() path exists at all."
            ),
            alternatives=[
                "el.click() / synthetic events - faster, but silently "
                "no-ops on real sites (observed on X).",
                "Trust the script's exit code - the X thread poster "
                "proved this reports success with no tweets.",
                "Vision-only element finding - out of scope; finding is "
                "DOM-based in v1.",
            ],
        ),
        topology=Topology(
            name="p3-gui-loop", kind="flowchart",
            nodes=[
                dict(id="snapshot", label="snapshot DOM"),
                dict(id="find", label="find element (ranked)"),
                dict(id="reverify", label="re-verify coordinates"),
                dict(id="click", label="real mouse click"),
                dict(id="fresh", label="fresh snapshot"),
                dict(id="validate", label="validate expected state"),
                dict(id="diff", label="screenshot diff"),
            ],
            edges=[
                dict(source="snapshot", target="find"),
                dict(source="find", target="reverify"),
                dict(source="reverify", target="click", label="not stale, not occluded"),
                dict(source="click", target="fresh"),
                dict(source="fresh", target="validate"),
                dict(source="validate", target="diff", label="state present"),
                dict(source="validate", target="snapshot", label="failed: stop run"),
            ],
        ),
        canonical_task=(
            "One plan step against a local page: snapshot, find, click, "
            "verify, diff."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - DOM parsing and "
            "ranking, coordinate/staleness checks, PNG diff codec, "
            "validation, plan execution against a fake browser, and the "
            "CDP bridge against a real headless Chromium (skips cleanly "
            "if Chromium cannot launch). Demo: ``python demo/demo.py`` "
            "drives a local test page."
        ),
        limits=(
            "No vision / no model: a control that exists only as pixels "
            "cannot be found. One page at a time, no iframes/shadow DOM, "
            "no file uploads, no retries inside a step, viewport-only "
            "screenshots."
        ),
        verdict=(
            "The most operationally honest project: it encodes two "
            "failures the Spark actually had, as code that cannot repeat "
            "them. Its boundary is explicit - DOM-visible controls only."
        ),
    ),
    dict(
        num=4, dir="project-04-three-tier-memory-engine",
        title="3-Tier Memory Engine",
        summary=(
            "Three tiers with different lifetimes: a per-session working "
            "scratchpad (dies with the session), episodic summaries "
            "produced by deterministic extractive compression of a "
            "finished session (decisions/facts/outcomes kept, chatter "
            "dropped, deduped, TTL-evicted, default 30 days), and "
            "semantic recall as a thin adapter over the Spark's existing "
            "common memory service (PARA + bge-m3) with a local keyword "
            "fallback. It adds only what the service lacks - it does not "
            "rebuild the service, is not wired into it, and uses its own "
            "data directory."
        ),
        adr=dict(
            id="ADR-004",
            title="Deterministic extractive compression; semantic recall stays an adapter",
            status="accepted",
            context=(
                "Episodic memory needs compression of finished sessions, "
                "but a model call per session would make recall cost and "
                "latency depend on a model, and the Spark already has a "
                "working semantic recall service. Rebuilding either would "
                "duplicate a working system."
            ),
            decision=(
                "Compress sessions with deterministic extractive rules "
                "(keep decision/fact/outcome, drop chatter, dedupe, "
                "decisions first) and no LLM. Tier 3 is a thin client "
                "for the existing service's POST /recall, with a local "
                "keyword fallback when the service is unreachable."
            ),
            consequences=(
                "Compression is free, instant, and exactly reproducible - "
                "but it cannot infer what an unmarked utterance meant, "
                "and a session of pure chatter leaves no record. The "
                "semantic fallback is keyword overlap, a degraded leg, "
                "not a replacement for embeddings."
            ),
            alternatives=[
                "LLM summarisation per session - better compression, but "
                "adds model cost/latency and non-determinism.",
                "Rebuild semantic recall inside the engine - duplicates "
                "the live service.",
            ],
        ),
        topology=Topology(
            name="p4-memory", kind="flowchart",
            nodes=[
                dict(id="session", label="live session"),
                dict(id="scratch", label="Tier 1 scratchpad"),
                dict(id="end", label="end_session"),
                dict(id="episodic", label="Tier 2 episodic summary"),
                dict(id="ttl", label="sweeper (TTL eviction)"),
                dict(id="semantic", label="Tier 3 semantic recall"),
                dict(id="recall", label="recall (tier order)"),
            ],
            edges=[
                dict(source="session", target="scratch"),
                dict(source="scratch", target="end"),
                dict(source="end", target="episodic", label="compress"),
                dict(source="episodic", target="ttl", label="expires"),
                dict(source="recall", target="scratch", label="1st"),
                dict(source="recall", target="episodic", label="2nd"),
                dict(source="recall", target="semantic", label="3rd"),
            ],
        ),
        canonical_task=(
            "One session lifecycle: remember facts, end the session "
            "(compress), recall the summary, sweep TTLs."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - scratchpad "
            "scoping/isolation, compression keep/drop/dedupe rules, TTL "
            "eviction (expired gone, live kept, eviction logged, semantic "
            "never evicted), the semantic adapter (fallback with the "
            "service down; the real /recall shape against a fake "
            "in-process service), unified recall ordering, persistence "
            "round-trips. Demo: ``python demo/memory_demo.py``."
        ),
        limits=(
            "Extractive compression only; no cross-session dedupe; "
            "single process, no locking; scratchpad values must be "
            "JSON-serialisable. The adapter's field mapping assumes the "
            "service's documented /recall shape."
        ),
        verdict=(
            "A good example of the set's discipline: build only the "
            "missing pieces, adapt to what exists. The compression rules "
            "are the weakest link - they are explicit, so they can be "
            "argued with, which is the point of writing them down."
        ),
    ),
    dict(
        num=5, dir="project-05-typed-multi-agent-swarm",
        title="Typed Multi-Agent Swarm",
        summary=(
            "A Researcher -> Coder -> Reviewer -> QA swarm with typed "
            "state passed between agents and validated at every handoff. "
            "SwarmState is a frozen dataclass; the supervisor validates "
            "it after every agent returns, owns all stage transitions, "
            "and treats a malformed handoff or stage change as an agent "
            "failure (retry, then replace from the role pool, then "
            "escalate). Reviewers vote; majority wins, a tie is broken "
            "by the configured conservative tie-breaker (request "
            "changes) or escalates. Roles and models mirror the Spark's "
            "real team (qwen3.8 research/QA, qwen3-coder:30b, "
            "muse-glimmer review); the demo and tests use deterministic "
            "stubs, so no model runs."
        ),
        adr=dict(
            id="ADR-005",
            title="Typed frozen state, validated at every handoff; supervisor owns transitions",
            status="accepted",
            context=(
                "Multi-agent handoffs fail silently when state is an "
                "untyped dict: a reviewer can receive code as an int, a "
                "coder can mark its own work approved, and nobody "
                "notices until delivery. The spec names Pydantic, which "
                "is not installed on the Spark."
            ),
            decision=(
                "SwarmState is a frozen dataclass with declared field "
                "types, validated strictly (a bool is not an int) plus "
                "stage gates (no review before research+code, DONE "
                "requires APPROVE) after every agent return. Agents "
                "return a new state via evolve() and must not touch "
                "stage/verdict/outcome - the supervisor owns those."
            ),
            consequences=(
                "A malformed handoff is caught at the boundary and "
                "handled (retry/replace/escalate), never passed on. "
                "Validation is hand-written in one place "
                "(swarm/state.py), so swapping in Pydantic later is a "
                "single-module change."
            ),
            alternatives=[
                "Pydantic models - the spec's choice; not installed, and "
                "installing it would add a dependency for one module.",
                "Untyped dicts with convention - the failure mode this "
                "project exists to prevent.",
            ],
        ),
        topology=Topology(
            name="p5-swarm", kind="flowchart",
            nodes=[
                dict(id="research", label="Research", role="Researcher"),
                dict(id="code", label="Write code", role="Coder"),
                dict(id="review", label="Review + vote", role="Reviewer"),
                dict(id="qa", label="QA", role="QA"),
                dict(id="done", label="Approved", role="Supervisor"),
                dict(id="escalated", label="Escalated", role="Supervisor"),
            ],
            edges=[
                dict(source="research", target="code"),
                dict(source="code", target="review", label="for review"),
                dict(source="review", target="qa", label="approved"),
                dict(source="review", target="code", label="changes requested"),
                dict(source="qa", target="done", label="passed"),
                dict(source="qa", target="code", label="failed"),
                dict(source="review", target="escalated", label="quorum / tie, no breaker"),
                dict(source="code", target="escalated", label="pool exhausted"),
            ],
        ),
        canonical_task=(
            "One swarm run: research, code, review, QA on a small task "
            "(the demo writes and reviews is_prime)."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - state-schema "
            "validation and stage gates, voting (majority, ties, "
            "tie-breaks), topology routing, supervisor failure handling "
            "(retry, replace, malformed/stage-breaking agents, quorum, "
            "correction rounds), end-to-end stub runs with audit trails. "
            "Demo: ``python demo/swarm_demo.py`` (happy path / "
            "disagreement / malformed handoff)."
        ),
        limits=(
            "Deterministic stubs in demo/tests; ModelBackedAgent wraps an "
            "injected call_fn and an Ollama client, but no model is "
            "called by the project itself. No parallel agent execution; "
            "one gate decision per request."
        ),
        verdict=(
            "The set's best statement of the supervisor pattern: the "
            "supervisor is a validator and a router, not a model. The "
            "conservative tie-break (a split review does not ship) is "
            "the bad-cop rule made executable."
        ),
    ),
    dict(
        num=6, dir="project-06-sandboxed-code-executor",
        title="Sandboxed Code Executor",
        summary=(
            "Runs agent-written Python inside a two-layer subprocess "
            "jail: static AST validation first (import allowlist of ~35 "
            "pure-computation stdlib modules, banned builtins, no dunder "
            "abuse, 64 KiB / 20k-node caps), then a runtime audit hook in "
            "the child (open restricted to the run dir, imports/sockets/"
            "subprocess refused live), plus process containment "
            "(scrubbed environment, fresh temp dir, rlimits for CPU / "
            "memory / file size / file count, wall-clock timeout killing "
            "the process group). E2B/gVisor do not exist on the Spark and "
            "user namespaces are blocked for the unprivileged user, so "
            "this is the honest subset - and the README says exactly "
            "where the boundary is."
        ),
        adr=dict(
            id="ADR-006",
            title="Two-layer subprocess jail; no microVM, and say so",
            status="accepted",
            context=(
                "The spec asks for E2B/gVisor microVMs with zero network "
                "egress. Neither exists on the Spark, and the primitives "
                "that would replace them (bwrap, unshare -n/-Urm, "
                "systemd-nspawn) are all blocked for the unprivileged "
                "user. The realistic failure modes of agent-written code "
                "still need stopping."
            ),
            decision=(
                "Build the strongest jail the box allows - AST validation "
                "plus a runtime audit hook plus rlimits - and document "
                "the gaps (no network namespace, no mount namespace, no "
                "CPU accounting across forks) instead of claiming "
                "microVM properties."
            ),
            consequences=(
                "Stops the realistic failure modes (banned imports, "
                "outside reads/writes, symlink escape, sockets, memory "
                "and CPU burn, fork bombs). It is a safety harness for "
                "buggy code, not a security boundary against a determined "
                "local attacker."
            ),
            alternatives=[
                "Wait for root / a microVM runtime - blocks the project "
                "indefinitely on an unavailable privilege.",
                "Run agent code directly - the failure mode the project "
                "exists to prevent.",
                "Claim microVM equivalence - dishonest; rejected.",
            ],
        ),
        topology=Topology(
            name="p6-sandbox", kind="flowchart",
            nodes=[
                dict(id="submit", label="submit code"),
                dict(id="ast", label="AST validation"),
                dict(id="launcher", label="launcher + audit hook"),
                dict(id="run", label="run (rlimits, timeout)"),
                dict(id="artifacts", label="artifacts out"),
                dict(id="reject", label="rejected"),
            ],
            edges=[
                dict(source="submit", target="ast"),
                dict(source="ast", target="reject", label="banned import / builtin / oversize"),
                dict(source="ast", target="launcher", label="valid"),
                dict(source="launcher", target="run"),
                dict(source="run", target="artifacts", label="exit 0"),
                dict(source="run", target="reject", label="hook blocked / timeout / OOM"),
            ],
        ),
        canonical_task="One sandboxed execution of agent-written code.",
        benchmark=(
            "``python -m unittest discover -s tests`` - validator "
            "(allowlist, banned builtins, dunder abuse, size caps), "
            "executor (timeouts, limits), isolation (outside reads/"
            "writes, symlink escape, cross-run contamination, network "
            "and subprocess blocks). Demo: ``python3 demo/demo.py`` "
            "(threat table with observed evidence per row)."
        ),
        limits=(
            "No network namespace (zero egress is enforced by blocking "
            "sockets, not removing the interface); no mount namespace; "
            "RLIMIT_NPROC is adaptive, not tight; dynamic exec is "
            "enforced statically only. Not a boundary against hostile code."
        ),
        verdict=(
            "The most honestly scoped project in the set: it names the "
            "primitives it cannot have and the threats it cannot stop. "
            "That honesty is the teardown - a sandbox that claimed "
            "microVM properties would be the dangerous artefact."
        ),
    ),
    dict(
        num=7, dir="project-07-inter-agent-sanitization-proxy",
        title="Inter-Agent Sanitization Proxy",
        summary=(
            "A proxy that sits between a sending agent and a receiving "
            "agent and scrubs a bus envelope before it crosses: control "
            "characters and bidi overrides stripped (R13), secret-looking "
            "patterns redacted without ever copying the value into a "
            "finding (R14), injection spans neutralised (R01-R05), "
            "markdown normalised per trust level (R07-R11), size caps "
            "(R12), privileged fields dropped for untrusted senders "
            "(R15), sender identity checked (R16), and whole-message "
            "blocking at 5+ injection spans (R06). Every decision cites "
            "a rule id. Trust levels: trusted (muse/vidyut/jarvis), "
            "internal, untrusted (default for unknown senders). "
            "Standalone library in v1 - not wired into the live bus."
        ),
        adr=dict(
            id="ADR-007",
            title="Rule-cited sanitization with trust levels; secrets never enter a report",
            status="accepted",
            context=(
                "Agents pass each other text that can carry prompt "
                "injections, secrets, and markdown that changes meaning "
                "across a trust boundary. A filter that silently rewrites "
                "text is unauditable, and a filter that logs what it "
                "redacted leaks the secret it was meant to protect."
            ),
            decision=(
                "Scrub in a fixed pipeline order (R13 -> R14 -> R01-R05 "
                "-> R07-R11 -> R12) with envelope rules R15/R16/R06, "
                "every change citing a rule id, and trust resolved as "
                "explicit argument > trust_map > trusted set > untrusted. "
                "Redaction records only the secret kind and offset, "
                "never the value."
            ),
            consequences=(
                "A sanitized message carries its own audit trail "
                "(rules_fired), and an untrusted sender cannot waive the "
                "human gate or impersonate another agent. Behaviour "
                "differs by trust level, so the same text can legitimately "
                "produce different outputs."
            ),
            alternatives=[
                "Block-or-pass only - loses legitimate messages that are "
                "one injection span away from clean.",
                "One rule set for all senders - either over-blocks "
                "trusted agents or under-protects against strangers.",
                "Log redacted values for debugging - leaks secrets; rejected.",
            ],
        ),
        topology=Topology(
            name="p7-proxy", kind="flowchart",
            nodes=[
                dict(id="sender", label="sending agent"),
                dict(id="r16", label="R16 identity check"),
                dict(id="r13", label="R13 control chars"),
                dict(id="r14", label="R14 secret redaction"),
                dict(id="r01", label="R01-R05 injection filter"),
                dict(id="r07", label="R07-R11 markdown (by trust)"),
                dict(id="r12", label="R12 size caps"),
                dict(id="receiver", label="receiving agent"),
                dict(id="blocked", label="blocked"),
            ],
            edges=[
                dict(source="sender", target="r16"),
                dict(source="r16", target="blocked", label="identity mismatch"),
                dict(source="r16", target="r13", label="identity ok"),
                dict(source="r13", target="r14"),
                dict(source="r14", target="r01"),
                dict(source="r01", target="r07"),
                dict(source="r07", target="r12"),
                dict(source="r12", target="receiver", label="sanitized"),
                dict(source="r01", target="blocked", label="R06: 5+ injection spans"),
            ],
        ),
        canonical_task=(
            "One envelope sanitized: an untrusted sender's message with "
            "an injection span and a link, cleaned and reported."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - per-rule "
            "behaviour, trust-level differences, envelope rules, secret "
            "non-leakage (values never appear in findings), size caps, "
            "CLI. Demo: ``python3 demo/demo.py`` (live proof, transcript "
            "in ``demo/evidence.txt``)."
        ),
        limits=(
            "Pattern-based, not semantic: novel injection phrasings "
            "outside the rule patterns pass. Markdown handling is "
            "per-trust-level heuristics. Standalone - not wired into the "
            "live bus; wiring it in is a separate decision."
        ),
        verdict=(
            "The set's security conscience, and the one whose audit "
            "property matters most: every change cites a rule, and the "
            "secret never enters the report. Its limit is also its "
            "honesty - patterns, not understanding."
        ),
    ),
    dict(
        num=8, dir="project-08-async-hitl-gate",
        title="Async HITL Gate",
        summary=(
            "Workflows that pause for a human before anything risky, "
            "then resume from serialised state, with a full audit trail. "
            "A gate step serialises the whole run to checkpoint.json, "
            "creates an ApprovalRequest (action, risk, details, expiry), "
            "and routes it to a channel; check() polls for approve / "
            "deny / expiry (deny policy, or one flagged escalation "
            "follow-up then deny - never hangs forever). The spec says "
            "Slack; Nitish uses Telegram, so the channel is pluggable: a "
            "local file-based approval inbox by default, a Telegram "
            "adapter over an injected transport. The library contains no "
            "network client at all - wiring a real bot is a separate, "
            "human-gated step."
        ),
        adr=dict(
            id="ADR-008",
            title="Telegram, not Slack; pluggable channel, file inbox by default",
            status="accepted",
            context=(
                "The spec names Slack. Nitish does not use Slack - the "
                "Spark's human gate lives on Telegram (approval cards) "
                "and a file-based task bus. Building a Slack integration "
                "would be a gate nobody uses, and baking a real bot token "
                "into a library would be a credential in a repo."
            ),
            decision=(
                "Ship a pluggable channel interface with two "
                "implementations: a local file inbox (default, fully "
                "offline) and a Telegram adapter over an injected "
                "transport (chat id and token supplied at runtime, token "
                "never logged or persisted). The approval message shape "
                "is identical on every channel."
            ),
            consequences=(
                "The gate is testable offline end to end, and the Telegram "
                "leg is provably inert until someone wires a transport. "
                "Expiry is enforced when check() runs - a scheduler must "
                "poll; nothing wakes the runner on its own."
            ),
            alternatives=[
                "Slack integration as specced - a gate on a channel "
                "nobody on this stack uses.",
                "Hardcode the Telegram bot - a credential in the repo; "
                "rejected outright.",
            ],
        ),
        topology=Topology(
            name="p8-gate", kind="state",
            nodes=[
                dict(id="running", label="running"),
                dict(id="paused", label="paused (state serialised)"),
                dict(id="approved", label="approved"),
                dict(id="denied", label="denied"),
                dict(id="escalated", label="escalated follow-up"),
                dict(id="completed", label="completed"),
            ],
            edges=[
                dict(source="*", target="running"),
                dict(source="running", target="paused", label="gate step reached"),
                dict(source="paused", target="approved", label="approve"),
                dict(source="approved", target="running", label="resume"),
                dict(source="running", target="completed"),
                dict(source="paused", target="denied", label="deny"),
                dict(source="paused", target="escalated", label="expired, policy escalate"),
                dict(source="escalated", target="paused", label="follow-up request"),
                dict(source="escalated", target="denied", label="second expiry"),
                dict(source="paused", target="denied", label="expired, policy deny"),
            ],
        ),
        canonical_task=(
            "One gated run: pause at the gate, approve in the inbox, "
            "resume to completion with pre-gate results reused."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - pause/serialize/"
            "resume round-trips (including resume in a fresh process), "
            "approve/deny/expiry semantics, audit completeness and "
            "replay, rendering and secret redaction, the Telegram adapter "
            "on a fake transport only (including a source scan proving no "
            "network imports). Demo: ``python demo/gate_demo.py`` (four "
            "scenarios, writes ``demo/evidence.txt``)."
        ),
        limits=(
            "Sequential steps; one gate decision per request (no "
            "multi-approver quorum); escalation is one follow-up, not "
            "routing to a different human; expiry needs a polling "
            "scheduler; step results must be JSON-serialisable."
        ),
        verdict=(
            "The set's compliance story: the gate is the only place a "
            "human can stop the machine, and it is built so the stop "
            "cannot be lost - serialised state, an audit log, and an "
            "expiry that defaults to deny, not to proceeding."
        ),
    ),
    dict(
        num=9, dir="project-09-self-healing-react-loop",
        title="Self-Healing ReAct Loop",
        summary=(
            "Agents that debug themselves, with deterministic rules "
            "instead of model calls: run the program in a safe executor "
            "(the subprocess jail from the Sandboxed Code Executor), parse the failure into a "
            "diagnosis (syntax / import / name / type / assertion / "
            "test_failure / timeout / unknown), pick the first repair "
            "strategy for that class (add a missing import, fix a typo, "
            "define a missing name, add a colon, close a bracket), apply "
            "it, and run again - bounded by max_attempts (default 3). "
            "Every exit is explicit: healed, attempts exhausted, no "
            "applicable strategy, repair produced no change, or oversize. "
            "Escalation always produces a structured report for a human. "
            "Assertions are never weakened and tests are never edited."
        ),
        adr=dict(
            id="ADR-009",
            title="Deterministic repair rules, not model repairs; never weaken an assertion",
            status="accepted",
            context=(
                "The Spark's live autonomous coding loop already heals "
                "builds by asking a local coder model for a patch - but "
                "that loop is tied to one app, one build script, one "
                "model. A reusable library needs repairs that are "
                "inspectable, and a model that 'fixes' a failing test by "
                "changing the test has fixed nothing."
            ),
            decision=(
                "Repair with deterministic rules only, tried in order per "
                "failure class, one error per attempt, first error only. "
                "Assertion, test-failure, timeout, type and unknown "
                "classes have no repair strategy: they escalate. The "
                "loop never edits a test and never weakens an assertion."
            ),
            consequences=(
                "Healing is reproducible and auditable - the same broken "
                "program heals the same way every time. The loop's reach "
                "is narrow by design: type errors and logic errors go to "
                "a human with a report instead of being guessed at."
            ),
            alternatives=[
                "Model-generated patches (the live loop's approach) - "
                "broader reach, but non-deterministic and tied to a model.",
                "Repair all errors in one pass - hides which fix fixed "
                "what; rejected.",
            ],
        ),
        topology=Topology(
            name="p9-react", kind="flowchart",
            nodes=[
                dict(id="run", label="run (safe executor)"),
                dict(id="observe", label="observe failure"),
                dict(id="diagnose", label="diagnose (classify)"),
                dict(id="strategy", label="pick repair strategy"),
                dict(id="repair", label="apply repair"),
                dict(id="healed", label="healed (exit 0)"),
                dict(id="escalate", label="escalate + report"),
            ],
            edges=[
                dict(source="run", target="observe", label="exit != 0"),
                dict(source="observe", target="diagnose"),
                dict(source="diagnose", target="strategy"),
                dict(source="strategy", target="repair", label="strategy applies"),
                dict(source="repair", target="run", label="retry, budget left"),
                dict(source="run", target="healed", label="exit 0"),
                dict(source="strategy", target="escalate", label="no strategy / no change"),
                dict(source="repair", target="escalate", label="attempts exhausted"),
            ],
        ),
        canonical_task=(
            "One healing run: a program with a missing import and a typo, "
            "healed in 3 executions (2 repairs) - the demo's scenario A."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - parser (each "
            "failure class + extraction), strategies (each repair fixes "
            "its target bug, plus the no-repair policy for assertions), "
            "loop (healing, retry-limit enforcement, escalation contents, "
            "timeout termination, oversize), executor (timeout, blocked "
            "socket/subprocess/outside writes). Demo: "
            "``python3 demo/run_demo.py`` (healable / retry-exhausted / "
            "unfixable, writes ``demo/evidence.txt``)."
        ),
        limits=(
            "Not a microVM (same honest boundary as the Sandboxed Code Executor). "
            "No TypeError "
            "repair yet. Single-line, single-error repairs; a file with "
            "N errors needs N attempts. Python only."
        ),
        verdict=(
            "The set's most disciplined loop: it knows exactly which "
            "failures it can fix and refuses the rest in writing. The "
            "refusal - escalate with a report - is the feature, not the "
            "gap."
        ),
    ),
    dict(
        num=10, dir="project-10-trajectory-eval-ci-gate",
        title="Trajectory Eval CI Gate",
        summary=(
            "Grade the journey, not just the answer: compare an agent "
            "run, step by step, against a golden DAG for the task, and "
            "block the merge when it deviates or regresses. A trajectory "
            "is an ordered step list plus outcome; a golden DAG is the "
            "expected steps, required flags, partial order (edges are "
            "before -> after; unordered steps may run either way), "
            "argument checks, retry budgets, weights, and forbidden "
            "actions. Grading aligns steps by (agent, action): full "
            "marks for a clean step, half for arg mismatch or wrong "
            "order, zero for missing/failed, small penalties for excess "
            "retries and extra steps, and outright failure for a "
            "forbidden step. Regression detection compares against the "
            "median of the last 5 runs. The CLI exit code (0 pass, "
            "1 fail, 2 usage) is the whole CI contract."
        ),
        adr=dict(
            id="ADR-010",
            title="Golden DAG as partial order; the CLI exit code is the CI contract",
            status="accepted",
            context=(
                "The Spark has benchmarks that check outcomes, but "
                "nothing grades how an agent got there or blocks a PR on "
                "the answer. A list-shaped golden reference would "
                "penalise harmless reordering; a gate that needs a "
                "dashboard to read would never be wired into CI."
            ),
            decision=(
                "The golden reference is a DAG, not a list: edges state "
                "ordering constraints, steps without an edge between them "
                "may run in either order. The gate is a CLI whose exit "
                "code is the verdict - 0 pass, 1 fail, 2 usage - with a "
                "report meant to be pasted into a PR comment."
            ),
            consequences=(
                "Reordering that preserves dependencies is free; "
                "deviations are graded per step with named codes "
                "(ARG_MISMATCH, OUT_OF_ORDER, MISSING_REQUIRED, "
                "FAILED_STEP, RETRY_EXCEEDED, EXTRA_STEP, FORBIDDEN_STEP). "
                "History is a local JSON file: one CI job at a time, no "
                "concurrency safety."
            ),
            alternatives=[
                "Golden list (total order) - simpler, but flags harmless "
                "reordering as failure.",
                "Score-only gate with no per-step grades - the verdict "
                "would be unactionable.",
                "Wiring into live CI now - a separate decision; the "
                "project ships the contract, not the wiring.",
            ],
        ),
        topology=Topology(
            name="p10-gate", kind="flowchart",
            nodes=[
                dict(id="traj", label="trajectory (recorded run)"),
                dict(id="validate", label="validate trajectory"),
                dict(id="align", label="align to golden DAG"),
                dict(id="grade", label="grade per step"),
                dict(id="regress", label="regression vs history"),
                dict(id="verdict", label="PASS / FAIL"),
                dict(id="history", label="history store"),
            ],
            edges=[
                dict(source="traj", target="validate"),
                dict(source="validate", target="align"),
                dict(source="align", target="grade"),
                dict(source="grade", target="regress"),
                dict(source="regress", target="verdict"),
                dict(source="regress", target="history", label="reads baseline (median of last 5)"),
                dict(source="verdict", target="history", label="main-branch runs append"),
            ],
        ),
        canonical_task=(
            "One gate evaluation: grade the triage-inbox trajectory "
            "against its golden DAG and return PASS/FAIL with reasons."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - schema "
            "validation, golden DAG construction, grading (each "
            "deviation class, penalties, thresholds), gate verdicts, "
            "regression detection (score drop, new failure mode, step "
            "regression), CLI exit codes. Demo: "
            "``python demo/run_demo.py`` (good run PASS, deviating run "
            "FAIL, regressing run FLAGGED)."
        ),
        limits=(
            "Matching is by (agent, action) only; argument checks are "
            "shallow; no semantic judgement of outputs. The gate trusts "
            "the trajectory it is given - a run that lies about its "
            "steps passes. Baselines are purely statistical (median of "
            "the last 5); slow drift inside the threshold is not flagged."
        ),
        verdict=(
            "The set's quality gate, and the one that makes the others "
            "auditable: it grades the journey, so a lucky answer cannot "
            "hide a broken path. Its trust assumption - the trajectory "
            "must be recorded by a trusted harness - is stated, not hidden."
        ),
    ),
    dict(
        num=11, dir="project-11-api-to-browser-fallback-router",
        title="API-to-Browser Fallback Router",
        summary=(
            "Resilient agents that adapt to broken environments: try the "
            "cheap urllib fetch first, classify any failure (404, "
            "blocked, timeout, connection_error, empty_body, "
            "marker_missing, http_error) instead of raising a bare "
            "exception, and spawn a headless browser only on a defined "
            "trigger - 404, blocked, timeout, marker_missing, "
            "empty_body - never on success, never for a connection error "
            "or a server error (a browser on the same machine fails the "
            "same way). The browser leg starts from the same goal and "
            "returns its result in the same shape, so the caller cannot "
            "tell which leg served it; one result object and one per-run "
            "state record show exactly which leg served each step."
        ),
        adr=dict(
            id="ADR-011",
            title="Cheap fetch first; browser only on a classified trigger; one result shape",
            status="accepted",
            context=(
                "The Spark's live-page-checks pattern says: read the text "
                "first, go live only when the text cannot settle the "
                "question. A router that falls back on any error wastes "
                "browser launches; one that falls back on none cannot read "
                "JS-rendered or bot-checked pages; one that returns "
                "different shapes per leg leaks the fallback into every caller."
            ),
            decision=(
                "Classify every fetch failure, fall back only for the "
                "trigger set (404 / blocked / timeout / marker_missing / "
                "empty_body), retry the browser leg at most twice per URL, "
                "and return one RouterResult shape whichever leg served "
                "the request. RoutingPolicy is data, not hidden code."
            ),
            consequences=(
                "A fetch success never spawns a browser; a connection "
                "error fails honestly instead of burning a browser launch "
                "on a host that is down. The trigger set is extendable "
                "when the API host and the site genuinely differ."
            ),
            alternatives=[
                "Browser always - correct but wasteful; a browser launch "
                "per check.",
                "Fetch only - cannot read JS-rendered or challenged pages.",
                "Fallback on any error - spends browser launches on "
                "failures a browser cannot fix.",
            ],
        ),
        topology=Topology(
            name="p11-router", kind="flowchart",
            nodes=[
                dict(id="route", label="route(url, marker)"),
                dict(id="fetch", label="fetch leg (urllib)"),
                dict(id="classify", label="classify failure"),
                dict(id="browser", label="browser leg (headless Chromium)"),
                dict(id="result", label="RouterResult (one shape)"),
                dict(id="fail", label="fail honestly"),
            ],
            edges=[
                dict(source="route", target="fetch"),
                dict(source="fetch", target="result", label="ok, marker found"),
                dict(source="fetch", target="classify", label="failed / marker missing"),
                dict(source="classify", target="browser", label="trigger: 404 / blocked / timeout / marker_missing / empty_body"),
                dict(source="classify", target="fail", label="no fallback: connection_error / http_error"),
                dict(source="browser", target="result", label="served"),
                dict(source="browser", target="fail", label="retries exhausted"),
            ],
        ),
        canonical_task=(
            "One routed check: fetch a page, fall back to the browser "
            "only if the fetch cannot settle the question."
        ),
        benchmark=(
            "``python -m unittest discover -s tests`` - fetch "
            "classification of every failure class, policy (trigger set, "
            "no-fallback cases), unified result shape and state records, "
            "router policy enforcement and retry cap, and the browser leg "
            "against a real headless Chromium vs local pages. Demo: "
            "``python demo/demo.py`` serves six localhost pages "
            "(ok/challenge/slow/gone/blocked/empty) and routes each."
        ),
        limits=(
            "The browser leg extracts rendered text only - no clicking, "
            "form-filling or login (that is the Computer-Use GUI Agent's job). "
            "No JavaScript "
            "challenge solving: a page still bot-checked after the retry "
            "cap fails honestly. One URL per route() call; no crawling, "
            "no concurrency, no caching; fetch bodies capped at 2 MB."
        ),
        verdict=(
            "The set's resilience pattern, formalised: the expensive leg "
            "is a fallback, not a default, and the fallback decision is "
            "data a reader can inspect. It adapts to broken environments; "
            "it does not defeat access controls."
        ),
    ),
]


def load_timings():
    path = HERE / "measured_timings.json"
    if not path.exists():
        raise SystemExit(
            "measured_timings.json missing - run measure_timings.py first"
        )
    return json.loads(path.read_text())


def cost_section(entry, timing):
    wall = timing["wall_seconds"]
    ran = timing["tests_ran"]
    passed = timing["passed"]
    suite = analyse_task(
        [StepUsage("full test suite", wall)],
        PRICES, tasks_run=ran or 0, tasks_succeeded=(ran if passed else 0),
    )
    lines = [
        "## Cost per task",
        "",
        "Priced at the stated assumption of "
        f"${PRICES.gpu_hour_usd:.2f}/GPU-hour (local compute = wall time "
        "x rate; the Spark is owned hardware, so this is a rental-"
        "equivalent assumption, not an invoice - see the toolkit's "
        "cost model). Local runs make no model calls, so there are no "
        "tokens to price and the cloud comparison is $0.00.",
        "",
        "**Measured** - full test suite, run on the Spark 2026-11-20:",
        "",
        f"- Command: ``{timing['command']}``",
        f"- Tests: {ran} ran, {'all passed' if passed else 'FAILED - see note'}",
        f"- Wall time: {wall:.2f}s",
        f"- Suite cost: ${suite.total_usd:.6f}",
    ]
    if ran:
        lines.append(f"- Cost per test: ${suite.cost_per_task:.6f}")
    lines += [
        "",
        "**Canonical task** - " + entry["canonical_task"],
        "",
    ]
    if ran:
        lines.append(
            f"Estimate, from the measured suite rate: one test execution "
            f"costs about ${suite.cost_per_task:.6f}; the canonical task "
            "is of that order (a single run of the project's core "
            "operation, not the whole suite). Treat as an estimate - the "
            "suite figure above is the measured anchor."
        )
    else:
        lines.append(
            "No measured anchor: the test suite did not report a test "
            "count, so no per-task estimate is offered."
        )
    if not passed:
        lines.append("")
        lines.append(f"Note: the suite did not pass when measured: {timing['note']}")
    lines.append("")
    return "\n".join(lines)


def render_teardown(entry, timing):
    adr = ADR(
        links=[f"{entry['dir']}/README.md"],
        **entry["adr"],
    )
    problems = validate_adr(adr, base_dir=PROJECTS)
    if problems:
        raise SystemExit(f"{entry['dir']}: ADR invalid: {problems}")
    topo = Topology(
        name=entry["topology"].name,
        kind=entry["topology"].kind,
        nodes=[Node(**n) for n in entry["topology"].nodes],
        edges=[Edge(**e) for e in entry["topology"].edges],
    )
    mermaid = render_mermaid(topo)
    parts = [
        f"# Teardown: {entry['title']}",
        "",
        f"Project status: DONE - `{entry['dir']}/`, "
        f"{timing['tests_ran']} tests, "
        f"{'all passing' if timing['passed'] else 'suite failing when measured'}.",
        "Teardown generated by the Public Architecture Teardown toolkit "
        "(`teardown` package; `python demo/generate_teardowns.py` "
        "re-renders this file). Diagrams are generated from declared "
        "topologies, not hand-drawn; cost figures are computed from the "
        "measured timings in `demo/measured_timings.json`.",
        "",
        "## The system in one paragraph",
        "",
        entry["summary"],
        "",
        "## ADR",
        "",
        render_adr(adr, base_dir=PROJECTS).rstrip().replace(
            "# ADR-", "### ADR-", 1
        ),
        "",
        "## Topology",
        "",
        "Generated from the declared topology:",
        "",
        "```mermaid",
        mermaid.rstrip(),
        "```",
        "",
        cost_section(entry, timing),
        "## Reproducible benchmark",
        "",
        "How to reproduce the project's own results:",
        "",
        entry["benchmark"],
        "",
        "Reproduce this teardown's figures with the toolkit:",
        "",
        "```bash",
        "python demo/generate_teardowns.py   # re-renders this file",
        "python demo/teardown_demo.py        # toolkit proof (ADR, cost, benchmark, diagram)",
        "```",
        "",
        "## What it is not (v1 limits)",
        "",
        entry["limits"],
        "",
        "## Verdict",
        "",
        entry["verdict"],
        "",
    ]
    return "\n".join(parts)


def main():
    timings = load_timings()
    OUT_DIR.mkdir(exist_ok=True)
    for entry in TEARDOWNS:
        timing = timings.get(entry["dir"])
        if timing is None:
            raise SystemExit(f"no measured timing for {entry['dir']}")
        text = render_teardown(entry, timing)
        slug = entry["dir"][len(f"project-{entry['num']:02d}-"):]
        path = OUT_DIR / f"{entry['num']:02d}-{slug}.md"
        path.write_text(text)
        print(f"wrote {path} ({len(text)} bytes)")


if __name__ == "__main__":
    main()
