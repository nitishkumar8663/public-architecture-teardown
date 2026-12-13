# Plausible Analytics

Public Architecture Teardown. Status: final draft, reviewed. Nothing here is published. Publishing is a separate gate call.

Research date: 13 Dec 2026. Every fact below was checked live that day against a primary source where one exists. Where a number comes from a secondary source, it is labelled as such. The latest public pageview total is from June 2022; no newer public figure exists.

## 1. The system in one paragraph

Plausible is privacy-friendly web analytics. A small script on a website sends each pageview to Plausible, and the owner gets a fast dashboard with no cookies and no personal data stored. The same codebase powers the paid cloud and the free self-hosted Community Edition, though the Community Edition leaves out premium features such as funnels, revenue goals, SSO, and the Sites API. All cloud visitor data is processed in the EU. The main servers are in Falkenstein, Germany, on Hetzner infrastructure, with database hosting on UpCloud in Finland and a Bunny CDN in Slovenia. Sources: https://plausible.io/about, https://github.com/plausible/analytics (README, Technology and Server location sections), https://plausible.io/security.

## 2. How it likely works inside

The stack is public, stated in the repo README: backend Elixir and Phoenix, PostgreSQL for general data, ClickHouse for analytics data, frontend React and Tailwind CSS. Source: https://github.com/plausible/analytics.

Topology, as declared:

```mermaid
flowchart TD
    site["Website with tracking script"]
    ingest["Elixir + Phoenix ingest"]
    sessions["In-memory session cache (GenServer)"]
    pg["PostgreSQL (sites, users, billing)"]
    ch["ClickHouse (pageview events)"]
    dash["Dashboard (React)"]
    site --> ingest
    ingest --> sessions
    ingest --> ch
    ingest --> pg
    dash --> ch
    dash --> pg
```

What each part does:

- The tracking script sends one lightweight event per pageview.
- The Elixir ingest service receives it. Active visitor sessions live in memory in an Elixir GenServer, so a repeat pageview does not cost a database lookup. This detail is secondary-sourced, from a case study citing Plausible sources, and is flagged as such. Source: https://faundr.dev/resources/case-studies/plausible.
- PostgreSQL holds relational data: sites, users, subscriptions.
- ClickHouse holds the raw pageview events in columnar form and answers dashboard queries from them.
- The React dashboard reads aggregates from ClickHouse.

Scale, as stated by the company: more than 23,000 paying subscribers, a team of 11, self-funded since 2018 with no outside investors, and more than 2,400 teams paying for five years or longer. The company has never spent on advertising. Sources: https://plausible.io/about (read 13 Dec 2026). The repo has about 30,000 GitHub stars. Source: https://github.com/plausible/analytics.

## 3. ADR

### ADR-001: Move analytics storage from PostgreSQL to ClickHouse

- **Status:** accepted

**Context**

By spring 2020 every pageview went into a single PostgreSQL table and totals were added up at query time. After a traffic spike the demo dashboard graph took 5 to 6 seconds to load. The product was growing and the query-time aggregation did not scale.

**Decision**

The move began in May 2020 and was live in production by early June 2020. Analytics storage moved to ClickHouse, keeping PostgreSQL for relational data. ClickHouse keeps raw events in columnar form and answers ad hoc queries fast without pre-computation.

**Consequences**

The dashboard graph went from 5 to 6 seconds to consistently around 500 milliseconds. Volume grew past 1B monthly pageviews, and the biggest customer now runs 150 million pageviews a month on the same shape. The cost is running two databases with different operational shapes, and the team has to know both.

**Alternatives considered**

- Pre-compute aggregates in PostgreSQL. Faster reads, but every new question needs a new rollup, and the team would be maintaining a second pipeline.
- Keep everything in PostgreSQL and scale the machine. Simple, but the 5 to 6 second dashboard was already the proof it does not hold.
- A managed analytics warehouse. Less to operate, more money per query, and data would leave the EU story.

**Links**

- https://plausible.io/blog/open-source-saas (June 2022, timeline entry for June 2020: "Moving the database to ClickHouse")
- https://p.vcta.dk/blog/may-2020-recap (Plausible's own May 2020 recap: migration started at the beginning of May, demo graph from 5 to 6 seconds to around 500 milliseconds)
- https://clickhouse.com/blog/plausible-analytics-uses-click-house-to-power-their-privacy-friendly-google-analytics-alternative (ClickHouse case study: Postgres dashboards took 5 seconds, ClickHouse under a second, biggest customer 150 million pageviews a month)
- https://github.com/plausible/analytics

## 4. Cost per task

Canonical task: ingest one pageview and make it countable on the dashboard.

No public infrastructure bill exists for Plausible, so the honest numbers are price-side and revenue-side, labelled as such. They are not Plausible's cost.

Current list prices, read from plausible.io in November and December 2026 (secondary reads, three sources agreeing; the pricing page itself is a slider on the homepage, and plausible.io/pricing returns 404):

| Monthly pageviews | Starter | Growth | Business |
| --- | --- | --- | --- |
| Up to 10,000 | $9 | $14 | $19 |
| Up to 100,000 | $19 | $29 | $39 |
| Up to 1,000,000 | $69 | $104 | $139 |
| Up to 10,000,000 | $169 | $254 | $339 |
| Above 10,000,000 | Custom | Custom | Custom |

Yearly billing is ten times the monthly price. Sources: https://crispstats.com/blog/plausible-pricing-explained (23 Nov 2026), https://gtmchik.com/blog/plausible-pricing (11 Dec 2026), https://metricspick.com/alternatives/plausible/ (26 Nov 2026).

Price per 1,000 pageviews on Starter, per month: $0.90 at the 10,000 tier, $0.19 at the 100,000 tier, $0.069 at the 1,000,000 tier, $0.017 at the 10,000,000 tier. That is the price the customer pays, not what it costs Plausible to serve. The curve is the point: volume makes each pageview cheaper by a factor of fifty from the smallest tier to the largest.

![Price per 1,000 pageviews on Plausible Starter, by tier](price-per-1000-pageviews.png)

Figure: Starter price per 1,000 pageviews a month, by tier. Built from the list prices above. Log scale.

Revenue per pageview, June 2022: $1M ARR reached 2 June 2022, at 7,000+ paying subscribers, 50,000+ websites, and more than 1B monthly pageviews. Source: https://plausible.io/blog/open-source-saas. That works out to roughly $0.08 of annual revenue per 1,000 pageviews. This is revenue per pageview, not cost. Do not present it as cost.

The cost side, using the toolkit model: local compute is wall time times a $0.50/GPU-hour rental-equivalent rate. Plausible runs on rented CPU servers in Germany and Finland, not on GPUs, so the toolkit rate is a comparison yardstick only. The real point is the ratio: one small team, no ad spend ever, and more than 2,400 teams have paid for five years or longer.

What to measure for the repo, with the toolkit: spin up the Community Edition with Docker, replay a synthetic pageview stream, and measure dashboard query time at 1M, 10M, and 100M stored events. That gives a measured cost curve instead of a guessed one.

## 5. What breaks first as usage grows

- Single region. Everything is in Germany and Finland. A regional outage or a customer base that goes global means latency for everyone outside Europe and one big blast radius.
- The in-memory session cache. It is fast and it is free, until the ingest service restarts and the sessions vanish, or until ingest has to run on more than one machine and two machines disagree about who is online.
- ClickHouse as a single cluster. It scales well, but the team has to operate it, back it up, and upgrade it. There is no managed escape hatch in the current shape.
- PostgreSQL for billing and accounts. It is the right tool, but it is also the one database where a bad migration locks the thing that takes money.

## 6. What you would do differently

- Put a queue in front of ingest, so a traffic spike waits instead of dropping events or slowing the dashboard.
- Split ingest from query. The dashboard should never compete with incoming pageviews for the same ClickHouse resources.
- Replicate the session cache or move it to a shared store, so ingest can run on more than one machine without losing sessions on restart.
- Keep the EU data story, but add a second region for reads, so a global audience does not all wait on Germany.

## 7. Verdict

Plausible is the proof that a tiny team can run a real analytics product if it picks one hard problem and refuses the rest. One database for questions, one database for records, no cookies, no ad spend, eleven people. The ClickHouse move in 2020 is the whole story: the day the dashboard got slow, they changed the storage engine instead of adding dashboards that apologise for it.

## Sources

Checked live 13 Dec 2026:

- https://plausible.io/about (23,000+ paying subscribers, team of 11, self-funded, 2,400+ teams paying 5+ years, no ad spend)
- https://plausible.io/blog/open-source-saas ($1M ARR 2 June 2022, 7,000+ subscribers, 50,000+ websites, 1B+ monthly pageviews, June 2020 ClickHouse move)
- https://p.vcta.dk/blog/may-2020-recap (migration started beginning of May 2020, demo graph 5 to 6 seconds to around 500 milliseconds)
- https://clickhouse.com/blog/plausible-analytics-uses-click-house-to-power-their-privacy-friendly-google-analytics-alternative (Postgres 5 seconds, ClickHouse under a second, biggest customer 150M pageviews a month)
- https://github.com/plausible/analytics (stack: Elixir, Phoenix, PostgreSQL, ClickHouse, React, Tailwind CSS; AGPLv3; about 30,000 stars; Germany server location)
- https://plausible.io/security (main servers Falkenstein, Germany, Hetzner; UpCloud Finland for database hosting; Bunny Slovenia CDN)
- https://crispstats.com/blog/plausible-pricing-explained, https://gtmchik.com/blog/plausible-pricing, https://metricspick.com/alternatives/plausible/ (current pricing tiers, secondary reads of plausible.io, Nov to Dec 2026)
- https://faundr.dev/resources/case-studies/plausible (secondary: in-memory GenServer session cache)
