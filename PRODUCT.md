# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

Mobile-first: most voters will meet this product on a phone, and that is a
confirmed product directive, not a styling preference.

## Users

Primary: voters checking their own members of Congress ahead of the 2028
elections, primaries included. Their job is to find out who funds their
representatives and whether those members are flagged, explained in plain
English.

Secondary: journalists, researchers, and campaigns who need figures they can
trace back to FEC filings.

## Product Purpose

The Receipts tracks money in Congress — who takes money from AIPAC, corporate
PACs, and other committees — and exposes the effect that money has on
politics, as a voter guide for 2028. Success means a voter can answer "who
funds my representative, and what did that money buy?" from the site.

## Positioning

Neighboring products (OpenSecrets, Track AIPAC) publish money summaries. The
Receipts' differentiator is the future feature set it intends to implement:
connecting money to its consequences — funding vs. election outcomes, vs.
polling and public perception, vs. in-session behaviour (votes and actions),
and vs. promise follow-through — layered on top of the complete candidate
coverage and ad-spending data also on the roadmap. No neighboring product
connects the money to outcomes, perception, behaviour, and follow-through in
one voter guide. The roadmap layers are the positioning; their sequencing and
exact scope remain open decisions.

## Operating Context

The product surfaces are the public site — the Story, Explore, and
Methodology pages served from GitHub Pages — and the public GitHub repo. FEC
bulk files and the FEC API supply the data; the dataset is re-pulled and
re-verified on the FEC reporting calendar, and the methodology is published
alongside the figures it produces.

## Capabilities and Constraints

- FEC filings are the source of truth; OpenSecrets is a cross-check only.
- Money columns are never blended: earmarked money is a subset of its
  headline column, and independent (outside) spending is never counted as
  money a campaign accepted.
- Every published headline figure is recomputed from the dataset before
  publication.
- The dataset rebuilds byte-identically from pinned FEC snapshots, so anyone
  can re-derive every figure.
- A flag is a money fact — the member took AIPAC PAC money or benefited from
  UDP spending — never a character judgment.
- Terminology follows methodology.md.

Open decisions, recorded as undecided:

- Phase 2 scope and timing: every candidate in the 2026 cycle, plus election
  outcomes.
- The ad-spending layer: Google first, Meta second.
- The perception layer: posts, statements, sentiment, and policy positions
  over time.

## Brand Commitments

The name is "The Receipts". Plain-English explanations lead and formal
definitions follow — the pattern the Methodology page already uses.

## Evidence on Hand

The committed dataset (congress-money-tracker.csv / .json) and its
methodology (methodology.md), the live site, and the FEC source files behind
them. There are no testimonials, press coverage, or third-party endorsements;
future work must not fabricate them.

## Product Principles

- Show the evidence, not just the verdict.
- Never blend money types.
- Plain English first, depth on demand.
- A flag is a money fact, not a judgment of character.
- Mobile-first: design for the phone in the voter's hand first.
