# Cal.com

Public Architecture Teardown. Status: staged draft, ready for Nitish to say go. Nothing here is published. Publishing is a separate gate call, and a fresh Unslop review runs at publish time.

Research date: 14 Dec 2026. Every fact below was checked live that day against a primary source where one exists. Where a number comes from a secondary source, it is labelled as such. Cal.com closed its commercial source in April 2026, so the public code that can be inspected today is Cal.diy, the community edition. The production system has diverged from it, by the company's own account.

## The system in one paragraph

Cal.com is scheduling infrastructure. A host connects Google, Outlook, Apple or CalDAV calendars, shares a booking link, and an invitee picks a slot that lands on both calendars without double booking. Teams add round-robin and collective events, routing forms, workflows and an API for embedding the whole booking flow in another product. It was founded in 2021 by Peer Richelsen and Bailey Pumfleet as Calendso, and the company says customers book in more than 100 countries, from solo consultants to companies with thousands of seats. Sources: https://cal.com/about (read 14 Dec 2026).

## How it likely works inside

The public stack is stated in the Cal.diy repository README: Next.js, tRPC, React, Tailwind CSS and Prisma, with PostgreSQL 13 or later and Node.js 18 or later as prerequisites, in a Turborepo monorepo. Source: https://github.com/calcom/cal.diy (read 14 Dec 2026; 50,828 stars and 15,912 forks that day). That is the community edition. The commercial product runs on Vercel Fluid Compute, by the company's own engineering writing, and its authentication and data handling were rewritten outside the public codebase before the April 2026 split. Its trust centre lists Vercel for hosting and CDN, AWS for database, object storage and backups, Cloudflare for DNS, CDN and bot protection, Upstash for caching and rate limiting including cached calendar free and busy slots, and Trigger.dev for background jobs such as booking emails and webhooks. Sources: https://cal.com/blog/scheduling-is-np-hard-we-need-responses-in-milliseconds, https://cal.com/blog/cal-com-goes-closed-source-why and https://trust.cal.com/subprocessors.

Topology, as declared:

```mermaid
flowchart TD
    booker["Booker on a booking page or embed"]
    routing["Routing: narrow the host pool first"]
    slots["Slot computation at request time (linear interval sweep)"]
    cache["Short-lived caches (busy times, slots)"]
    calendars["External calendars: Google, Outlook, Apple, CalDAV"]
    pg["PostgreSQL via Prisma (hosts, schedules, bookings, limits)"]
    greedy["Greedy host choice: fairness, then priority, then least recently booked"]
    booking["Booking write, calendar event, workflows"]
    booker --> routing
    routing --> slots
    slots --> cache
    cache --> calendars
    slots --> pg
    slots --> greedy
    greedy --> booking
    booking --> pg
    booking --> calendars
```

What each part does:

- Routing narrows the host pool per booker before any availability is computed. In the company's worked example, routing trims a 3,000-host round-robin event to 40 qualified hosts before the expensive question is asked.
- Slot computation runs at request time, not from a precomputed table. Every constraint becomes intervals on one absolute time axis: weekly schedules in the host timezone, date overrides, out-of-office periods, travel schedules that shift timezone mid-month, busy times from every connected calendar, booking limits, minimum notice, buffers and slot intervals. The intervals are sorted once and swept once.
- Timezone conversion happens once per day per rule, at the boundary. The inner loops compare plain UTC millisecond values. Daylight saving and travel timezone swaps are handled in that one expansion loop.
- Collective events are a two-pointer merge of sorted interval lists, folded host by host, stopping early when the common list goes empty. Busy times are subtracted in one sorted sweep. A booking limit that hits its cap becomes one synthetic busy interval for the whole period, so the slot loop never checks limits per slot.
- Reads are batched. Bookings and out-of-office days for all hosts load in one query each, concurrently, then limits in a second batched round. Results are grouped in memory, and availability math then touches no database. The per-host function is typed to require the pre-fetched data, so a per-user query cannot quietly come back.
- External calendars sit behind a cache with strict rules: one miss fetches the full 90-day horizon in one provider call, many simultaneous misses collapse into one batched call, and an error caches nothing, because caching a failed call as free time would offer slots on top of real meetings.
- Host choice is greedy. Round-robin selection is three ordering filters: largest fairness shortfall, then highest priority, then least recently booked. No lookahead, no backtracking.

Scale, as stated by the company: 22M bookings all time, 1.5M bookings in the last 30 days, 1.8M monthly attendees, more than 1M verified signups and $11M ARR, up 132 percent year on year. Those are company figures from its own slide deck, snapshot dated 3 Aug 2026, labelled there as straight from the database and from Stripe. They are founder claims, not independently audited. Source: https://slide.cal.com/grok-bot (read 14 Dec 2026). The public metrics page that used to carry these numbers is still down for an analytics migration. Source: https://cal.com/open (read 14 Dec 2026).

The open source story changed in April 2026. On 14 Apr 2026 the company announced the commercial product was going closed source, giving one reason: security, because AI tools can now scan a public codebase for vulnerabilities systematically. On 15 Apr 2026 the public repository became Cal.diy under the MIT licence, changed from AGPL 3.0, with organizations and teams, routing forms, workflows, instant booking, the AI phone agent, SAML and SSO, insights and API v1 removed. Cal.diy keeps the core scheduling logic, the app store, the booking flows and API v2, is maintained by former Cal.com interns, and its README says it is strictly recommended for personal, non-production use. Enterprise self-hosters get access to the private repository. Sources: https://cal.com/blog/cal-com-goes-closed-source-why, https://cal.com/blog/cal-diy-open-source-to-closed-source, https://github.com/calcom/cal.diy.

## Architecture decision record

### Compute availability at request time, greedily, and never search

- **Status:** accepted

**Context**

A booking page looks like it shows free times. Underneath, one month of bookable slots is the intersection of every constraint on every host: schedules in several timezones, overrides, out-of-office periods, busy times from external calendars, limits, buffers and notice periods. Finding an optimal meeting time for a group under individual availability constraints is NP-hard. The company is precise about where the hardness lives: enumerating one host's free slots is polynomial interval math, and the NP-hard part is the optimisation on top, such as the fairest assignment of future bookings. A booking page gets a couple of hundred milliseconds, because the deadline is a booker staring at a spinner. Exhaustive search feels instant for a 5-person team and takes many seconds for a 3,000-member organization.

**Decision**

Compute slots at request time and refuse the search at every step. Enumeration stays linear: constraints become UTC intervals, sorted once, swept once. Optimisation is greedy: routing discards unqualified hosts first, then host choice is fairness, priority and recency filters in that order. Caches in front of the computation are short-lived by design, because precomputed availability goes stale the moment a meeting lands on a host calendar, and stale availability offers times that are already taken. The system runs on Vercel Fluid Compute, where billing is dominated by active CPU, so waiting on a calendar API is nearly free and burning CPU on a combinatorial search is exactly what costs money.

**Consequences**

The greedy cascade over 40 routed hosts is about 100 comparisons, well under a millisecond, against roughly 10 to the power 40 possible assignments for the next 25 bookings. Measured on the author's own 15-minute event against the production API: slot computation in tens of milliseconds, warm-cache response 30 to 75 milliseconds, cold request about 600 milliseconds, of which 200 to 300 milliseconds is one Google free and busy call. The honest gap is teams: a 20-person team page takes about 3 seconds, because link configuration, bookings, limits and out-of-office rows for every host come from tables holding millions of records, and some of those queries are still slow. The trade-off is also real in correctness: greedy can hand a narrow window to the wrong booking and block a later, more constrained one. The company accepts that, because the shortfall math self-corrects over time and the exhaustive answer arrives after the booker has given up. The next step they describe is a higher-level cache for round robin that stores, for a month of slots, the count of available hosts, decremented by each booking, recomputed only when a slot count gets low.

**Alternatives considered**

- Precompute availability in a background job and serve it from a table. Rejected by the company: busy times change whenever any calendar changes, every booking consumes a slot, and the question is shaped per booker by timezone, duration, window and routing. Precomputing every combination is its own combinatorial explosion, and the answer goes stale.
- Exhaustive or solver-based optimisation, the way airline crew scheduling gets hours on dedicated clusters. Rejected: the budget is a couple of hundred milliseconds, not hours, and the search grows exponentially with hosts.
- Long-lived availability caches. Rejected: stale availability is worse than slow availability, because it offers taken times and creates the double bookings the product exists to prevent.
- A separate scheduling microservice with its own store. Not described by the company. The shape they describe is one application, batched Postgres reads, in-memory interval math, and provider calls behind a strict cache.

**Links**

- https://cal.com/blog/scheduling-is-np-hard-we-need-responses-in-milliseconds (the decision, the measurements and the stated gaps)
- https://cal.com/blog/engineering-in-2026-and-beyond (vertical slice architecture, Prisma coupling, five engineering teams)
- https://cal.com/blog/cal-com-goes-closed-source-why (14 Apr 2026 closed-source announcement)
- https://cal.com/blog/cal-diy-open-source-to-closed-source (15 Apr 2026 technical changes, AGPL 3.0 to MIT)
- https://github.com/calcom/cal.diy (public stack and self-hosting terms)

## Cost per task

Canonical task: compute one month of bookable slots for a booking page and confirm one booking without a double booking.

No public infrastructure bill exists for Cal.com, so the honest numbers are price-side and revenue-side, labelled as such. They are not Cal.com's cost.

Current list prices, read from cal.com/pricing on 14 Dec 2026: Individuals free for one user with unlimited links, calendars and meetings. Teams $12 per user per month billed yearly, saving 25 percent, which puts monthly billing at $16 per user per month. Organizations $28 per user per month billed yearly, $37 billed monthly. Enterprise custom. The monthly figures are arithmetic from the stated 25 percent saving and agree with secondary reads of the same page in November and December 2026. Source: https://cal.com/pricing.

Price per booking on Teams, per seat per month at $12: $1.20 if that seat takes 10 bookings a month, $0.24 at 50 bookings, $0.12 at 100 bookings, $0.024 at 500 bookings. That is the price the customer pays per booking, not what it costs Cal.com to serve. The free tier is the sharper point: unlimited meetings at $0, so the marginal booking is priced at zero and paid for by team seats.

Revenue per booking, August 2026: $11M ARR and 1.5M bookings in the last 30 days, both company figures from 3 Aug 2026. Annualising the booking rate gives about $0.61 of annual revenue per booking, or about $611 per 1,000 bookings. This is revenue per booking, not cost, and it mixes free and paid bookings, so do not present it as cost or as price. Source: https://slide.cal.com/grok-bot.

The cost side, using the toolkit model: local compute is wall time times a $0.50 per GPU-hour rental-equivalent rate. Cal.com runs on Vercel Fluid Compute, billed mainly on active CPU, not on GPUs, so the toolkit rate is a comparison yardstick only. The useful ratio is in their own measurements: tens of milliseconds of slot computation against 200 to 300 milliseconds waiting on one Google free and busy call. The expensive part of a booking page is not the maths. It is asking other people's calendars, which is why the cache rules matter more than the algorithm.

What to measure for the repo, with the toolkit: run Cal.diy with Docker Compose, seed hosts with overlapping schedules across timezones, and measure slot computation time at 1, 30, 300 and 3,000 hosts, cold and warm. That gives a measured curve for the claim that enumeration stays linear while the search they refuse would not.

## What breaks first as usage grows

- Team availability reads. Already measured by the company: a 20-person team page takes about 3 seconds, and some queries against tables holding millions of records are still slow. This breaks before the algorithm does, because the algorithm is linear and the reads are not yet.
- External calendar providers. One Google free and busy call is 200 to 300 milliseconds of a roughly 600 millisecond cold request. A provider outage or rate limit turns into slow or failed booking pages, and the cache deliberately stores nothing on error, so every retry pays full price.
- The greedy corner case. A narrow availability window handed to the wrong booking blocks the only slot a later, more constrained booking could use. Rare per booking, guaranteed at volume, and visible to the customer as a wrong answer rather than a slow one.
- The split codebase. The commercial product and Cal.diy now diverge, with authentication and data handling already rewritten on the private side. Security fixes have to be backported in both directions, and the community edition carries a personal, non-production warning while still being the code outsiders can inspect.

## What you would do differently

- Ship the round-robin host-count cache they describe, then extend the same trick to collective events with a versioned availability summary per host, invalidated by calendar change events rather than by time.
- Treat provider calls as the product: push-based calendar sync with webhooks where providers support it, so busy times arrive as events instead of being fetched on the booking path, and the 90-day cache becomes a fallback rather than the main mechanism.
- Add a bounded repair pass after greedy assignment: check only the bookings that a new booking displaced or blocked, within a fixed millisecond budget, so the known corner case gets fixed without reopening the search.
- Publish the metrics page again, or publish the numbers somewhere stable. A company that built its name on building in public now has its scale figures in a slide deck and a migration notice, which makes every outside claim about it weaker than it needs to be.

## Verdict

Cal.com is the proof that the hard part of scheduling is not showing a calendar. It is answering an NP-hard question in a couple of hundred milliseconds, across other people's calendars and timezones, without ever offering a taken slot. Their answer is discipline, not a clever algorithm: intervals on one axis, one sweep, greedy host choice, short-lived caches, and a refusal to let any computation depend on the product of two large numbers. The April 2026 closed-source move is the same instinct applied to the codebase: when the cost of openness changed, they closed the product and left the community edition under MIT.

## Sources

Checked live 14 Dec 2026:

- https://cal.com/about (founded 2021 by Peer Richelsen and Bailey Pumfleet as Calendso, 100+ countries, millions of bookings, solo consultants to thousands of seats, 2,000-seat sales team example, Teams $12 and Organizations $28 per user per month, annual billing saves 25 percent, backers including Seven Seven Six and OSS Capital)
- https://slide.cal.com/grok-bot (company slide deck, snapshot 3 Aug 2026: 22M bookings all time, 1.5M bookings last 30 days, 1.8M monthly attendees, 1M+ verified signups, $11M ARR up 132 percent year on year)
- https://cal.com/open (public metrics temporarily unavailable, analytics migration)
- https://cal.com/pricing (Individuals free, Teams $12 per user per month yearly, Organizations $28 yearly, Enterprise custom, 25 percent yearly saving)
- https://cal.com/blog/scheduling-is-np-hard-we-need-responses-in-milliseconds (request-time computation, greedy cascade, interval sweeps, batched reads, 90-day provider cache, Vercel Fluid Compute, measured latencies, 3,000-host and 40-host worked example)
- https://cal.com/blog/cal-com-goes-closed-source-why (closed-source announcement, security reason, Cal.diy under MIT, production divergence)
- https://cal.com/blog/cal-diy-open-source-to-closed-source (features removed, AGPL 3.0 to MIT, former interns as maintainers, 53 and 62 GitHub Action workflows)
- https://cal.com/blog/engineering-in-2026-and-beyond (five engineering teams, vertical slices, Prisma coupling, stable and profitable claim)
- https://github.com/calcom/cal.diy (Next.js, tRPC, React, Tailwind CSS, Prisma, PostgreSQL 13+, Node.js 18+, MIT, personal non-production warning, 50,828 stars, 15,912 forks)
- https://trust.cal.com/subprocessors (Vercel hosting and CDN, AWS database and storage, Cloudflare, Upstash cached free and busy slots, Trigger.dev background jobs)
- https://cal.com/blog/seed and https://cal.com/blog/cal-v-1-5 ($7.4m seed led by OSS Capital, 25M Series A led by Seven Seven Six)
