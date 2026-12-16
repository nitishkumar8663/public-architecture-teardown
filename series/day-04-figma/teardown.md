# Figma

Public Architecture Teardown

Research date: 16 Dec 2026. Every fact below was checked live that day against a primary source where one exists. Where a number comes from a secondary source, it is labelled as such. Where a number is a company or founder claim, it is labelled as such, not audited. We also ran it ourselves on 16 Dec 2026: two free accounts, one throwaway team-folder file, live sync and a clash test. That test is written up below and in full in probe-log.md. What it could not observe, exact load times, payload size, network traffic and offline and reconnect, is listed there and not claimed here.

## The system in one paragraph

Figma is a design tool that lives in your browser, and the file is the product. You open a link, and the design is there, with everyone else's cursors moving on it live. There is no desktop app to install, no file to email, no "final version" to lose track of. One file is one web page with a unique URL, and that page is the source of truth for the whole team. It was founded in 2012 by Dylan Field and Evan Wallace. The company says more than 13 million people use it a month, two-thirds of them not designers, and 95 percent of the Fortune 500 use it. Those are S-1 figures from March 2025. Revenue was $749 million in 2024, and $1,055.8 million in 2025. Sources: Figma S-1 via https://www.mostlymetrics.com/p/figma-ipo-s1-breakdown (July 2025) and Figma's 2025 Form 10-K, filed 18 Feb 2026, as reported by secondary reads of the filing.

## How it likely works inside

The stack is public, stated in Figma's own engineering blog posts, read in full on 16 Dec 2026. The client is C++ compiled to WebAssembly, rendering through WebGL in the browser. The multiplayer server is written in Rust, one process per file, talking to clients over WebSockets. File contents sync through multiplayer. Everything else, comments, users, teams, projects, lives in Postgres and syncs through a separate system. Checkpoints go to S3. The journal that makes multiplayer reliable is DynamoDB. The Postgres fleet that was one database in 2020 is now vertically partitioned and horizontally sharded through a Go proxy called DBProxy.

Topology, as declared:

```mermaid
flowchart TD
    browser["Browser client (C++ / WebAssembly, WebGL)"]
    mp["Multiplayer server (Rust, one process per file, WebSocket)"]
    journal["Journal (DynamoDB write-ahead log, sequence numbers)"]
    s3["Checkpoints (S3, every 30-60s)"]
    pg["Postgres (comments, users, teams, projects; sharded via DBProxy)"]
    livegraph["LiveGraph (schema-based realtime DB, GraphQL-inspired, 2019 plan)"]
    browser --> mp
    mp --> journal
    mp --> s3
    mp --> pg
    browser --> pg
    pg --> livegraph
    livegraph --> browser
```

What each part does:

- The browser client is the whole application. It is written in C++ and compiled to WebAssembly, with a 2D WebGL rendering engine. Opening a file downloads a copy of it. From then on, updates travel both ways over a WebSocket. The client applies its own changes immediately so the tool feels instant, and discards incoming server changes that conflict with its own unacknowledged ones so the screen never flickers. Offline editing works for an arbitrary amount of time; on reconnect the client downloads a fresh copy and reapplies its offline edits on top.
- The multiplayer server is one process per document, and it is the central authority. It keeps the latest value any client sent for a given property on a given object. That one sentence is the whole sync model, and it is why the architecture decision record below turns on it. The server also handles validation, ordering and conflict resolution. It is written in Rust.
- The journal is the safety net. It is a write-ahead log in DynamoDB. Every change multiplayer accepts is written to it asynchronously, each with a sequence number that only goes up for that file. Checkpoints carry the current sequence number. If multiplayer crashes, it loads the latest checkpoint and replays the journal entries with a higher sequence number. The goal is under one second of data loss. At publication in 2022 the journal handled over 2.2 billion received changes a day and saved 95 percent of edits within 600 milliseconds. One multiplayer instance owns each file, enforced by a lock row in DynamoDB, so two instances can never write conflicting histories.
- Checkpoints are the slow path. Every 30 to 60 seconds multiplayer encodes the whole file, compresses it and uploads it to S3. Before the journal existed, a crash could lose up to 60 seconds of work. The journal writes about every half a second instead, and journal entries are incremental changes, not whole files.
- Postgres holds everything that is not the document itself: comments, users, teams, projects. In 2019 it was a single database instance on one of the beefiest AWS machines, by design. By the end of 2022 it was caching, read replicas and about a dozen vertically partitioned databases. Since 2023 it has been horizontally sharded: related tables move together in groups called colos, sharing a shard key (UserID, FileID or OrgID), and a Go service called DBProxy sits between the application and PgBouncer, parses each query and routes it. Logical sharding came first, through Postgres views, so production traffic ran through the sharded layout before any data moved. The first sharded table went live in September 2023 after about nine months of work, with about ten seconds of partial availability on primaries. That section is secondary-sourced; the original Figma post's URL could not be retrieved, and the figures agree across four independent summaries.
- LiveGraph is the planned realtime layer from the 2019 infrastructure post: a schema-based realtime database inspired by GraphQL, where a client subscribes to a query and gets push notifications whenever the results change. It was described as the most ambitious undertaking, not as a shipped component, so treat it as a 2019 plan.
- Load time is a first-class metric. Figma measures it as app initialisation plus downloading the design file plus rendering the whole design for the first time. In June 2017, switching the C++ client from asm.js to WebAssembly improved load time by more than three times regardless of document size. That is a 2017 company claim, and it was Firefox-only at the time because two Chrome bugs blocked it. Do not read it as a current measurement.

Scale, as stated in the S-1: 13M+ monthly active users in the quarter ended 31 March 2025, two-thirds non-designers, about 30 percent developers. 95 percent of the Fortune 500 use it. FY2024 revenue $749 million, up 48 percent from $505 million in 2023. Q1 2025 revenue $228.2 million, up 46 percent, annual recurring revenue $912 million. Gross margin 88 percent. Net dollar retention 134 percent in 2024, 132 percent in March 2025. 1,042 customers pay over $100,000 a year, and more than 40 pay over $1 million. Organisation plus Enterprise plans are 70 percent of revenue, and about 70 percent of enterprise deals started from a Professional-plan user. 85 percent of monthly users are outside the US, but only 53 percent of revenue is non-US. The 2024 net loss of $732 million was almost entirely $889 million of one-time stock compensation from the terminated Adobe acquisition, which also paid Figma a $1 billion breakup fee. Since the S-1, the 2025 Form 10-K reports revenue of $1,055.8 million, up 41 percent, and a net loss of $1,250.5 million including $1.36 billion of stock compensation. Those 2025 figures come from secondary reads of the filed 10-K, not from reading the filing itself.

The free tier is small on purpose. Starter is free, with unlimited drafts, but only 3 Figma Design plus Sites files, 3 FigJam files and 3 Figma Slides files in a single folder, 30 days of version history, no Dev Mode and no team libraries. Collaborators invited to a draft on Starter get view-only access, but a file moved into the team folder supports real-time collaboration with unlimited editors, so co-editing one of the 3 folder files is free. A Full seat on Professional is $16 a month, on Organisation $55, on Enterprise $90.

## Architecture decision record

### One server decides, per property, last move in wins

- **Status:** accepted

**Context**

When Figma started building multiplayer in 2015, no design tool had live collaborative editing, and the standard algorithm for it was operational transforms, the technique behind Google Docs. Operational transforms handle long text documents well, but they are very complicated to implement correctly: operations propagate at finite speed, states diverge, and the combinations of states and operations explode. Figma is not a text editor. Its documents are trees of shapes, each with properties like position, size and colour. The team wanted the simplest system that could do the job, because a simpler system is easier to reason about, implement, debug, test and maintain. It also had to work offline, feel instant, and never let two clients diverge forever.

**Decision**

A central server is the authority, and the conflict rule is last-writer-wins at the property level. The document is a tree of objects, modelled as a map from object ID to a map from property to value. The multiplayer server keeps the latest value any client sent for a given property on a given object. Two clients changing unrelated properties on the same object never conflict. Two clients changing the same property on unrelated objects never conflict. A conflict happens only when two clients change the same property on the same object, and then the document ends up with the last value sent to the server. No timestamp is needed because the server defines the order. Changes are atomic at the property boundary: if one person changes a text value from B to AB while another changes it to BC, the result is AB or BC, never ABC. That is accepted because Figma is a design tool, not a text editor. The server is one process per file, so every editor of a file talks to the same authority. Clients apply their own changes immediately and discard incoming changes that conflict with their own unacknowledged ones, so nobody sees flicker.

**Consequences**

The good ones are real. The rule is three lines long and the whole team can hold it in their heads. Most edits never conflict at all, because designers usually touch different shapes or different properties. Offline editing falls out naturally: the client keeps its edits, reconnects, downloads a fresh copy and reapplies them. The cost is also real and permanent. When two people grab the same shape and change the same setting at the same time, one of them loses, silently. There is no merge, no warning, no trace of the losing move in the document. The undo buffer on the deleting client is the only copy of deleted data, because the server deletes everything about a deleted object. And the whole model depends on one server process per file staying up and staying the only owner, which is why the journal and the DynamoDB lock exist.

**Alternatives considered**

- Operational transforms. Rejected by Figma's own account: overkill for the problem, a combinatorial explosion of states, very hard to implement correctly. The right tool for Google Docs, the wrong tool for shapes.
- True conflict-free replicated data types. The system is inspired by them, and Figma's post walks through grow-only sets and last-writer-wins registers, but true CRDTs are built for decentralised systems with no central authority, and they carry performance and memory overhead Figma did not need. The server already defines order, so the timestamp and tie-breaking machinery could be dropped.
- A text-style merge for the conflicting case. Not built. The property boundary is the merge, and the AB versus BC example is the documented acceptance: the tool chooses one whole value instead of trying to combine two.

**Links**

- https://www.figma.com/blog/how-figmas-multiplayer-technology-works/ (the rule, stated in full, Evan Wallace, 16 Oct 2019)
- https://www.figma.com/blog/making-multiplayer-more-reliable/ (the journal, the lock, the 600ms figure, Darren Tsung, 20 Oct 2022)
- https://www.figma.com/blog/webassembly-cut-figmas-load-time-by-3x/ (the 3x load time claim, Evan Wallace, 8 Jun 2017)
- https://www.figma.com/blog/under-the-hood-of-figmas-infrastructure/ (single database, LiveGraph, Oregon latency, 21 Nov 2019)

## What we tested ourselves

On 16 Dec 2026 we opened one throwaway file in a team folder with two free Starter accounts and edited it from both at once. Nothing was paid and no existing file was touched.

- Moves synced both ways within a few seconds, three times in a row. New shapes added by one editor appeared live for the other, and both windows showed the other editor's cursor.
- The clash test: one window moved the same shape to X -200, the other immediately moved it to X 200. Both windows ended at X 200. The first window got no warning or dialog. Its move was silently overwritten, exactly as the rule above says.
- The file loaded and reloaded fast enough that no delay was perceptible, and doubling it from 3 shapes to 6 made no perceptible difference. That is a tiny file, so it proves nothing about big ones.

Two honest limits. The clash moves were a few seconds apart, not the same millisecond, so this proves last move wins for near-simultaneous edits and supports, but does not strictly prove, the exact same-instant case. And this browser could not show network traffic or take a tab offline, so payload size, the multiplayer host and offline and reconnect remain untested. Full log in probe-log.md.

## Cost per task

Canonical task: one multiplayer edit, one shape moved, delivered to one other editor on the same file.

No public infrastructure bill exists for Figma, so the honest numbers are price-side, labelled as such. They are not Figma's cost.

Current list prices, read from Figma's own pricing page on 16 Dec 2026 (https://www.figma.com/pricing/): Starter $0 a month, 3 Figma Design plus Sites files, 3 FigJam files, 3 Figma Slides files, one folder, unlimited drafts, 150 AI credits a day up to 500 a month. Professional Full seat $16 a month, Dev seat $12, Collab seat $3. Organisation Full $55, Dev $25, Collab $5, billed annually. Enterprise Full $90, Dev $35, Collab $5, billed annually.

The price of the canonical task is close to zero at the margin, and that is the point. On Starter the edit is free, within the three-file limit. On Professional, one Full seat is $16 a month, and it covers unlimited edits. The revenue side, labelled as revenue and not cost: FY2024 revenue of $749 million against 13 million monthly users works out to roughly $58 of annual revenue per monthly active user. The two figures cover different periods (FY2024 revenue, March 2025 users), so treat it as an order of magnitude, not a precise rate.

The cost side, using the toolkit model: local compute is wall time times a $0.50 per GPU-hour rental-equivalent rate. Figma runs on CPU, not GPUs, so the toolkit rate is a comparison yardstick only. The useful ratio is in Figma's own numbers: the journal handles over 2.2 billion received changes a day and persists 95 percent within 600 milliseconds, and clients send updates every 33 milliseconds. The expensive part of a Figma edit is not the edit. It is keeping one server process per file alive, holding the file in memory, and writing every change twice: once to the journal, once to a checkpoint.

Part of that is now measured. The two-account test above proved sync within a few seconds and the silent last-move-wins clash, on free accounts, because a team-folder file co-edits free while Drafts do not. Still unmeasured: exact time to usable in milliseconds, total payload and request count, and a cache curve on a file big enough to matter. Those need network tooling this browser does not expose. See probe-log.md.

## What breaks first as usage grows

- One server process per file. It is the authority, the bottleneck and the blast radius for that file. A file with many editors hammers one process, and if that process dies, the file is dark until another takes over from the checkpoint plus the journal. The DynamoDB lock exists because of this.
- The single database, then the sharded one. In 2019 the whole product sat on one Postgres instance on one of the beefiest AWS machines, and Figma said so itself. That bought simplicity and then ran out of room. The fix took years: a dozen vertical partitions by 2022, then horizontal sharding with DBProxy from 2023, with the first table taking nine months. Every reshard is a rehearsed failover with seconds of partial availability.
- File load with big shared libraries. Early Figma loaded every shared component available to a user when a file opened. That strains as design elements near 10,000, and it is why the next generation of infrastructure loads only what the client asks for. A file that opens slowly is a file people stop opening.
- Distance. More than 80 percent of weekly users are outside the US, and their latency is the round trip to Oregon. Every multiplayer edit is a round trip to the file's server process. Remote proxies and multiplayer closer to users were the 2019 plan; until the server moves, the speed of thought is capped by the speed of light to Oregon.
- The conflict rule itself. Last-writer-wins is silent. Two people grabbing the same shape at the same time lose one move with no warning and no trace. At small scale that is a shrug. At the scale of a whole company editing one design system file, it is a real way to lose work.

## What you would do differently

- Make the losing move visible: keep a short per-property history of the last few values, so the editor who lost can see what they lost and take it back in one click, instead of the move vanishing without a trace.
- Shard the metadata database before it forces the issue. Figma did this, and the nine-month first table is the proof of the cost of waiting: start the logical sharding while the single instance still has room, not after it is the thing everyone is afraid to touch.
- Move multiplayer closer to the editors, not just proxies in front of it. The file's server process should live in the region where most of that file's editors are, with the journal as the cross-region safety net, instead of every edit paying the Oregon round trip.
- Load shared components on demand, and say so in the product. The 2019 post names this as the next generation; the fix is a client-server contract change, not a bigger machine, and it is what keeps a 10,000-element library from punishing every file open.

## Verdict

Figma is the proof that a multiplayer product does not need a clever algorithm, it needs a simple rule and a server willing to enforce it. One process per file, one value per property, last move in wins. The journal is the honest footnote: the rule is simple, so the reliability has to live somewhere else, and it lives in a DynamoDB log that writes every half second. The bet scales to 13 million people a month and a billion dollars of revenue, and the strain shows exactly where the bet is thinnest: one process per file, one database that took four years to shard, and a conflict rule that deletes the loser's work without telling them.

## Sources

Checked live 16 Dec 2026:

- https://www.mostlymetrics.com/p/figma-ipo-s1-breakdown (S-1 breakdown, July 2025: 13M+ MAU, $749M FY2024, 95% Fortune 500, retention, revenue mix)
- https://www.figma.com/blog/how-figmas-multiplayer-technology-works/ (Evan Wallace, 16 Oct 2019, updated 7 Jul 2026: the conflict rule, offline, reparenting, fractional indexing)
- https://www.figma.com/blog/making-multiplayer-more-reliable/ (Darren Tsung, 20 Oct 2022, updated 29 Apr 2024: journal, DynamoDB, 600ms, 2.2B changes a day, Rust)
- https://www.figma.com/blog/webassembly-cut-figmas-load-time-by-3x/ (Evan Wallace, 8 Jun 2017, updated 29 Apr 2024: 3x load time, 20x parse, Firefox-only)
- https://www.figma.com/blog/under-the-hood-of-figmas-infrastructure/ (21 Nov 2019, updated 7 Jul 2026: single database, 10,000 elements, Oregon, LiveGraph)
- https://www.figma.com/pricing/ (current prices, read live 16 Dec 2026)
- https://help.figma.com/hc/en-us/articles/13838684089751-Starter-plan-overview (Starter limits, read live 16 Dec 2026: 3 files, one folder, view-only draft collaborators)
- https://status.figma.com and https://status.figma.com/api/v2/summary.json (All Systems Operational, 17 of 17 components, 0 open incidents, read 16 Dec 2026)
- Postgres scaling, secondary: summaries of Sammy Steele, "How Figma's databases team lived to tell the scale", Figma engineering blog, Mar 2024, via https://soumitrasaha.com/my-reads/figma-databases-team-scale/, https://sysdesign-wiki.pages.dev/sources/2026-04-21-figma-how-figmas-databases-team-lived-to-tell-the-scale/, https://techreport.ngo/databases/how-figma-s-databases-team-lived-to-tell-the-scale/, https://graph8.com/build/magazine/issue-01/spotlight-sammy-steele-figma/
- FY2025 figures, secondary reads of the filed 10-K: https://raisebase.co/blog/figma-2025-form-10-k-revenue-cash-and-net-loss, https://www.fool.com/earnings/call-transcripts/2026/02/18/figma-fig-q4-2025-earnings-call-transcript/
