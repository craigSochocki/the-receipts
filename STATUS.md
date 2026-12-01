# Congress Money Tracker — Status Snapshot

**As of: Thursday, November 26, 2026**

## What is built

- **Refactor (Nov 22; code-quality pass DONE Nov 24, see "Running / next").** One pipeline step at a time onto
  `receipts/domain/` (rules, Money in exact cents) and `receipts/fec/` (typed
  readers), each step byte-identical. Done: `pull_money`,
  `pull_other_committees`, `pull_self_funding`. **Direction change (Craig, Nov 22):** stop migrating
  the old scripts one by one; build silver tables (people,
  candidacies, money facts) in DuckDB from the typed readers, for all
  candidates, and rebuild today's dataset as a view over them,
  byte-identical. **Floats:** an exact-decimal recomputation of every
  all-IE candidate-cycle (2,228) and every baseline roster total (37)
  on `fec-bulk-2026-11-22` matches the float pipeline to the cent, so
  float drift is latent, not active; the IE reader
  (`receipts/fec/independent_expenditures.py`) is exact by construction and
  reproduces the pipeline's per-candidate totals and exclusion counts
  exactly. The three old IE scripts have since been retired (all-IE is read from the store, PR #13). **Silver store, first gold view (Nov 22):**
  `receipts/store/build_store.py` loads every FEC candidate summary,
  committee, contribution to a candidate (6.56M, each counted once,
  exclusions labeled) and independent expenditure into
  `data/store/receipts.duckdb` (~124 MB, ~90 s). Weball is kept as
  filed; the 586 double-count corrections are rows in
  `summary_corrections`. The `accepted_money` view reproduces
  `money_pas2_weball.csv` and `money_per_cycle.json` (after
  `apply_dedup`) byte for byte; CI checks it (`check_gold.py`). **Seats, terms,
  candidacies (Nov 22):** `seats` (714: 435 voting House + 6 delegates
  on the 2024 map, 173 new seats in the 9 states with a new map for 2026
  per `data/source/house_maps.yaml`, 100 Senate), `terms` (555 in the
  119th from congress-legislators, 535 in the 120th from the roster,
  labeled unofficial), `candidacies` (130,952 from the FEC candidate
  master, pinned as `fec-candidates-2026-11-23`, linked to seats for
  2024/2026 where the file allows; Senate specials and filing errors
  such as MI-80 stay unlinked). The 6 seats with no 120th member are
  the 5 uncalled House seats and Alaska's Senate seat. Next: races and
  results (MIT Election Lab for history, media calls for 2026, labeled
  by source and officialness). **Reconciliation fix (Craig, Nov 22):** the
  weball col-26 comparison now excludes party committees, as col 26
  does (Form 3 line 11(b) vs 11(c)), and reports party money as its own
  line (`pas2_party_committees_cents`). It had been including them,
  contrary to its own description. Diagnostics only; dataset unchanged.
  **Finding:** the fit got slightly worse — all-cycle residual
  $31.4M → $43.8M, exact matches 21 → 20 — so col 26 does not match
  "all non-party committee money" cleanly; mechanism still open.
  Lamb's check compares gross pas2 (incl. $7,000 earmarks) where the
  reconciliation nets earmarks; left as-is because it would change his
  public note.

- **Pinned snapshots + baseline (branch `claude/rebaseline`, PENDING
  CRAIG'S REVIEW — not on master) — Nov 22.** Why: every CI run since
  Nov 13 and both scheduled refreshes (Nov 15, Nov 22) failed. CI
  rebuilt from a LIVE FEC download, the FEC updates its bulk files in
  place, and ~60 expected figures were typed into scripts and
  `config.yaml`, so any new filing "failed" the rebuild and a refresh
  could never land. The Nov 12 inputs were never saved and are gone.
  What changed: (1) FEC bulk is now pinned as immutable GitHub Releases
  (`fec-bulk-<date>`, raw files + SHA256SUMS + PROVENANCE.tsv; first one
  `fec-bulk-2026-11-22`, 315 MB) — "FEC snapshot" workflow +
  `./fetch_snapshot.sh`. (2) Every data-dependent expected figure moved
  to `data/source/baseline.json` (111 keys: roster totals, clean/tier
  counts, named spot cases, and what the public page says);
  `receipts/common/baseline.py`; `python3 receipts/rebuild.py --rebaseline`
  records a new snapshot's figures and the baseline diff is the review.
  `config.yaml` `verification` keeps policy values only. (3) The site
  checkers compute their expectations from the embedded data
  (`receipts/site/expectations.py`) instead of typed literals; the 2026
  targets intro count is computed at build (was a typed "192").
  (4) CI stages the pinned snapshot; the weekly cron is paused.
  **Rebaselined to `fec-bulk-2026-11-22`:** 54 of 111 baseline figures
  moved; 650 of 664 rows changed (`data_as_of` on all; money on some).
  Biggest moves: corporate PAC career +$3,234,500.00
  ($975,463,084.00), other-committee career +$6,475,381.00, all-IE 2026
  +$469,098.24. **Two members lose Strict-clean:** Luke Bronin (D,
  House; $5,000 corporate PAC) and Mark Kelly (D, Senate; $3,500
  corporate PAC) — Strict clean roster-wide 98 → 96, 120th 84 → 82
  (House 70 → 69, Senate 14 → 13). Tier moves: Adams and J. Jackson
  below_threshold → dirty (Balanced); Garcia, Lankford, Luján, K. Mullin
  below_threshold → dirty (Lenient). Balanced not-dirty 203 → 201,
  Lenient 257 → 253. 2028 targets Strict 192/13 → 193/14, Balanced
  133/6 → 135/6, Lenient 103/3 → 105/3. Dirtiest top 5 order unchanged
  (Bell +$1,000, Guthrie +$16,500; next-four $15.21M → $15.23M).
  Verification: rebuild byte-identical on re-run and on Python 3.11 /
  3.12 / 3.13 (csv md5 6ada15a535ce1865b9485ff2f2b4ebbf, json md5
  f5b46dbcb954c4443c4fa9edb81797c1, after the coverage-date / Lamb-note
  change below); 152 dataset audits pass; site
  verifier passes incl. the runtime smoke test; a tampered baseline
  fails both gates (negative test). The Nov 12 baseline was seeded from
  the old literals and the committed Nov 12 dataset, so the
  `baseline.json` diff between the two commits is the full old → new
  record. **Coverage dates moved (Craig, Nov 22):** pas2 Sep 30 → Oct 14
  (dense through the pre-general cutoff, 2 rows after), weball
  unchanged at Oct 14, IE Oct 31 → Nov 3 (dense through Election Day,
  a trickle after); the page's cutoffs line and methodology table now
  read them from `config.yaml` (they were typed). **Lamb note fixed:**
  his `data_notes` reconciliation sentence was typed ($96,500 pas2 /
  $32,650 residual) and went stale on this snapshot; it is now
  generated ($105,750.00 pas2 / $129,150.00 weball / $23,400.00
  residual) and audited. **Open, for Craig:** (b) methodology.md prose still quotes Nov 12 figures (banner added at
  the top; baseline.json is authoritative); (c) DONE Nov 23: the one-cent all-IE
  mismatch CI reported Nov 13 could not be reproduced (the inputs are
  gone); all-IE money is now summed in exact cents (`receipts/store/all_ie.py`),
  with every published figure unchanged on this snapshot; (d) DONE Nov 23: `scheduled-refresh.yml`
  is replaced by `fec-refresh.yml` (weekly snapshot → rebaseline → pull request);
  (e) remaining named-person assumptions in the smoke test (Stevens as
  the first tracker row / drill-down target).

- **Static site — DONE Nov 12.** `docs/index.html` is generated from the
  canonical dataset by `receipts/site/build_site.py` (one command regenerates
  it; `receipts/site/verify_site.py` checks it). Single self-contained page, no
  external dependencies, dataset embedded in a compact positional encoding
  (1.6 MB for 664 rows). Content parity with the private tracker artifact
  (v6): search; filters (Congress, chamber, party, state, leadership-only,
  clean-in-2026); sort by every money column; totals strip + footer;
  per-person drill-down (FEC IDs, cycle-by-cycle tables, UDP-by-cycle,
  ranks, notes, self-funding/topline/other-committee/all-IE); leaderboards
  (Top 20 total accepted, Top 10 UDP benefit, Top 10 self-funding, Top 10
  all-IE); party-by-chamber breakdown; clean-money view (74 verified clean:
  64 House + 10 Senate; Luria the one unverified, 3 ran unopposed); 2026 primary-target list
  (192 House Democrats); methodology section; CSV download from the same
  embedded figures. The 14 complete-picture columns are switchable views,
  not one 25-column table. Verification: embedded data round-trips exactly
  (0 mismatched fields), all headline figures recomputed from the embedded
  data match, page JS parses, local serve returns 200, Node runtime smoke
  test passes (table + every tab render, drill-down, CSV), generator
  deterministic apart from the timestamp. **LIVE Nov 12:** Craig enabled
  GitHub Pages (publishing source `docs/` on `master`) and the site is
  public at https://craigsochocki.github.io/the-receipts/ — verified the
  live page serves the methodology content with correct figures. Never
  hand-edit `docs/index.html` — edit the generator. **Data-as-of stamp —
  DONE Nov 12 (commit `8d7129b`):** the page carries a visible "Data as
  of" stamp — coverage end dates from `config.yaml` (committee money
  through Sep 30, 2026; individual / self-funding / topline through Oct
  14, 2026; independent expenditures through Oct 31, 2026) plus the build
  time — checked by `verify_site.py`.

- **Landing-first redesign — DONE Nov 12.** The default view is now a calm front
  door (one column, max 680px): dirtiest in 2026 top 5 first (Stevens $31,025,889.44 —
  more than the next four combined, ~2.04× — computed at render, the comparison line
  only if it holds), then the clean story (74 of 535, 64 House + 10 Senate), then the
  find-your-member finder, one freshness line, one "Explore the full data" button.
  `#explore` in the URL opens the full-data workspace (six tabs, filters, table,
  methodology) with the story and finder removed from above the table; no URL state
  for filters/tabs (Change 2, queued). Stat cards and the totals strip now live in
  the workspace only — the front door carries no repeated totals. Person marks on
  every surface (front-door lists, finder results, drill-down headers, leaderboards,
  clean table, full table): party chip (D blue, R red, I gray, other stored labels
  gray with the label shown, always letter + color) and outcome label (Won / Uncalled
  / Not returning, derived from `in_120th`; "Not returning" is not "Lost" — see
  methodology §8 item 21). Verifier + smoke test cover the front-door figures (with
  a negative test), the mode hash, and the marks (spot-checks Stevens D / Not
  returning, El-Sayed D / Won, Guthrie R / Won, Hernández PPD / Won). Dataset
  byte-identical through the build (csv md5 2e93fa51f148865a9003a75996830bea, json
  md5 10a5b0018f315e9f9894ba4f5d3f1479).

- **Dirty-first leaderboards + composition charts — DONE Nov 12.** Leaderboards tab now leads with dirtiness: Top 20 dirtiest in 2026, Top 20 dirtiest career (new `dirty_career` column = corporate PAC + AIPAC direct + UDP benefit, career; roster total $1,070,633,247.20; Stevens #1 at $36,864,670.88; null only for Armstrong), then Top 20 total accepted — kept, but after the dirty lists, because total accepted measures fundraising scale, not dirtiness. The Tracker table's default sort is now Dirty 2026 desc (was total accepted). Methodology §12 states the framing plainly: individual contributions are NOT dirty money. Front door now carries House + Senate hemicycle charts (after the clean story, before the finder; side by side on desktop, stacked on mobile): one dot per seat, chamber total in the middle, party by color (chip palette) and dirtiness by fill — solid = dirty, hollow ring = verified clean, gray hollow ring = not judged (unopposed/unverified), dashed gray ring = uncalled. House plots the 435 voting seats (Dirty D 198, Clean D 58, Dirty R 169, Clean R 2, Unopposed 2, Unverified 1, Uncalled 5); Senate 100 (Dirty D 44, Clean D 9, Dirty R 44, Dirty I 1, Clean I 1, Uncalled 1); the 6 non-voting delegates are listed, not plotted (Clean D 3, Clean R 1, Unopposed R 1, Dirty PPD 1). All figures computed at render; verifier + smoke test cover the board order, the default sort, and the chart dot counts per category (with a no-hardcoded-counts check). Dataset md5s after the build: csv 0ef36dd4519f912ae1cca4b0fce95bfb, json 6455cbda6946f2d3628a2179540b044f (changed only by the added `dirty_career` column, plus a de-duplication of six 2026 `data_notes` segments that a targeted `compute_2026` re-run had doubled; the full rebuild reproduces the committed dataset byte-identically).

- **Composition charts reworked — DONE Nov 12.** Craig found the House hemicycle hard to read, so both charts were replaced. House is now a 15-row x 29-column waffle grid (435 bubbles), filled one column at a time left to right, grouped Clean D, Dirty D, Dirty R, Clean R, then Unopposed / Unverified / Uncalled at the far right. Senate is now 50 tiles, one per state in a 10 x 5 grid, each labeled with its state code and split in half, one half per senator (halves ordered by party, then name). New encoding, Craig's scheme: clean is solid party color (D blue #1e40af, R red #991b1b, I gray #374151); dirty is black with the party color inside — a single centered dot on the House waffle, a dotted pattern on the Senate tiles; unopposed/unverified are gray hollow / white, uncalled is dashed / empty. Alaska's Senate tile is half Murkowski (R, dirty) and half uncalled; every other state has two named senators. Charts are stacked full-width on the front door (the 680px front door was too narrow to read them side by side). Counts unchanged and reconciled (House 430 named + 5 uncalled = 435; Senate 99 named + 1 uncalled = 100); methodology §17 rewritten for the new layouts. Dataset byte-identical through the build (csv md5 0ef36dd4519f912ae1cca4b0fce95bfb, json md5 6455cbda6946f2d3628a2179540b044f).

- **Scrollytelling front door — DONE Nov 12.** The front-door stack is now a scroll-driven story in seven chapters, dirtiest first: (1) hook — the dirtiest fact in big type (Stevens $31.03M in dirty money in 2026, more than the next four combined, ~2.04×); (2) the dirtiest top 5, revealing row by row; (3) what counts as dirty — dirty is corporate PAC + AIPAC direct + UDP benefit, individual contributions are not dirty, career dirty across the tracker $1.07B (computed); (4) the clean ones (74 of 535); (5) the whole chamber — waffle + state tiles; (6) your member — the finder; (7) the data — freshness line + Explore the full data. Chapters reveal on scroll via IntersectionObserver (fade + slight rise); the waffle fills column by column (40ms per column) and Senate tiles stagger as they enter view; headline figures count up from 0 to the computed value on entry. Content is fully visible with JS disabled or if the observer never fires (hidden state lives under `html.js` only), and `prefers-reduced-motion` renders everything instantly with no count-ups. No scroll-jacking, no pinned sections, no parallax; mobile-first single column. Full-data mode (`#explore`) untouched. Verifier + smoke test cover the chapter order, the reveal/reduced-motion paths, and the count-up end values (with a literal scan + negative test for the explainer figures). Dataset byte-identical through the build (csv md5 0ef36dd4519f912ae1cca4b0fce95bfb, json md5 6455cbda6946f2d3628a2179540b044f).

- **2028 primary targets — DONE Nov 12.** New full-data tab next to the 2026 tab (kept untouched as history): "the dirtiest Democrats to watch for 2028 primaries" — a watchlist from 2026-cycle dirty money, NOT a ballot prediction (retirements unknown, 2028 filings not open, 2026 partial). House: same rule as the 2026 tab (120th House Democrats, dirty_2026 > 0) — 192 rows, top five Boafo $5,745,013.28, Bell $3,446,667.69, Aguilar $1,359,750.00, Jeffries $1,259,000.00, Clark $1,166,250.00. Senate: Class 3 Democrats only, dirty_2026 > 0 — 13 rows, led by Hassan $407,388.00, Wyden $304,500.00, Schatz $279,400.00 (all thirteen corporate-PAC-only dirty in 2026). New `senate_class` dataset column (1/2/3 for senators, null otherwise), read from the Senate-term `class` field in `legislators-current.yaml` — own term where held into 2026, else the 2026 seat-holder's class (Brown 3 via Husted); render-time derivation from FEC cycles was tested and fails on all three attempts, documented in methodology §14. Audit (n) in `verify_dataset.py` re-derives it independently: 0 mismatches, 120th C1 33 / C2 32 / C3 34, 16 Class 3 Democrats (Kelly/Bennet $0 and Warnock −$3,500 corp-PAC refund are the three not on the tab). Front-door pointer in the Data chapter opens the tab by in-page navigation (onclick, no URL state — Change 2 still queued). Verifier + smoke test cover the counts, the Senate top 3, the computed intro (literal scan + negative test), and the tab order. Dataset md5s after the build: csv edaf65eb6850c498f7436c05098338c0, json 436211b328d3682c8f7104e6a2b57325 (changed only by the added `senate_class` column; every other value byte-identical).

- **Tiered dirty rule + corporate PAC tolerance presets — DONE Nov 12.**
  New dataset columns (rebuilt via `receipts/rebuild.py`, byte-identical on
  re-run, all 140 audits passing — 107 pre-existing + 33 new): `aipac_udp_flag_2026`
  (AIPAC direct > $0 OR UDP benefit > $0 — always on, not tolerance-based;
  231 in the 120th, 291 roster-wide) and `tier_balanced_2026` /
  `tier_lenient_2026` (`clean` / `below_threshold` / `dirty`, null exactly
  where `clean_2026` is null). Thresholds in `config.yaml`
  (`tolerance_presets`): Balanced (default) corp > $100k AND > 5% of 2026
  receipts; Lenient corp > $250k AND > 10%. The middle tier is never called
  clean and always shows the dollar amount. Tiers in the 120th: Balanced
  clean 84 / below_threshold 119 / dirty 328, Lenient clean 84 /
  below_threshold 173 / dirty 274 (null 4); not-dirty 203 Balanced, 257
  Lenient. Corp-only (211 in the 120th): 93 stay dirty under Balanced, 41
  under Lenient. 2028 targets under each preset: Strict 192 House / 13
  Senate Class 3, Balanced 133 / 6, Lenient 103 / 3. **Net-negative fix
  (same change):** `clean_2026` is now True when `dirty_2026 <= 0` — 17
  members flip False -> True (10 in the 120th, incl. Patrick Ryan on a
  -$15,000 AIPAC refund with corp $0), so Strict clean in the 120th is
  **84 of 535** (70 House + 14 Senate), not 74. **Known discrepancy vs the
  build spec, for Craig to confirm:** the spec's recount put Balanced /
  Lenient not-dirty at 201 / 253; the coherent partition gives 203 / 257 —
  the recount left Ryan and the below-threshold members with a negative
  AIPAC component (Balanced: Emily Randall; Lenient: Randall, Sylvia R.
  Garcia, Suhas Subramanyam) counted neither clean nor dirty. See
  methodology §14. Dataset md5s after the build: csv
  6666f009e6a5a3e84ab2ac2f76fd50bf, json
  d9b7e77d289641773748cfa2458ac299 (only `clean_2026` changes among
  pre-existing fields — exactly the 17 flips — plus the 3 new columns).
  Snapshot of the pre-change dataset:
  `data/snapshots/congress-money-tracker-pre-tiered-rule.csv/.json`. The
  site (front door, Explore, finder) still renders the pre-change figures
  until the site build picks up the new columns — site work queued separately.

- **Tolerance preset control + Balanced default (site) — DONE Nov 12.**
  The site now embeds the three new columns and defaults to Balanced:
  front-door story 203 of 535 not dirty (150 House + 53 Senate) with the
  tolerance labeled; an Explore control (Strict / Balanced / Lenient)
  recomputes live the header stats, table tier badges, clean tab,
  breakdown column, and the 2028 targets tab (Strict 192 House / 13
  Senate Class 3, Balanced 133 / 6, Lenient 103 / 3). The AIPAC/UDP flag
  has its own badge (231 in the 120th, always on); the middle tier reads
  "Below threshold" with its corporate PAC amount always shown. Charts
  stay Strict per methodology §17 (House Clean D 64, Senate Clean D 13;
  rows sum 435 / 100). Verification: `verify_site.py` passes (100 checks,
  incl. new flag/tier/targets checks; its stale pre-fix expectations were
  updated to methodology §14/§17 in the same change), Node smoke test
  passes and exercises `setPreset()` across all three presets, and a
  standalone Node harness re-verified the live switching against the
  embedded dataset. Dataset byte-identical through the build (csv
  6666f009e6a5a3e84ab2ac2f76fd50bf, json d9b7e77d289641773748cfa2458ac299).

- **Automation (GitHub Actions) — DONE Nov 12; SUPERSEDED Nov 23** (CI now
  rebuilds from the pinned snapshot; `fec-refresh.yml` replaced
  `scheduled-refresh.yml` — current setup in AGENTS.md §8). Original entry: workflows in
  `.github/workflows/` (committed Nov 12, 2026, `713f67f`).** `ci.yml` runs
  on push + pull request to `master`: download bulk → `receipts/rebuild.py` →
  fail unless the rebuild reproduces the committed dataset byte-identically
  (`git diff --exit-code` on the CSV/JSON) → build + verify the site. No
  deploy step (Pages serves `docs/` automatically); `contents: read`; no
  secrets needed. `scheduled-refresh.yml` runs weekly, Sunday 09:00 UTC,
  plus manual `workflow_dispatch` (e.g. right after the Dec 3 post-general
  deadline): same pipeline, then the freshness step (only when the
  `FEC_API_KEY` repository secret is set — added Nov 12, 2026 (first
  scheduled run will confirm it by logging whether freshness ran or
  skipped); without it the step logs a skip line), then a commit + push back to
  `master` as `github-actions[bot]` (`data: refresh from FEC bulk
  <YYYY-MM-DD>`) only if the dataset changed or the site changed apart
  from its generation timestamp (timestamp ignored via `git diff -I`). A
  failed rebuild/verify commits and pushes nothing. That push triggers CI,
  which re-verifies. No cache of the bulk data: every run re-downloads
  fresh with `./download_bulk.sh` (~315 MB) — see `README.md`,
  "Automation (GitHub Actions)", for the reason. See also the F24 item
  under Open questions (closed Nov 12, pending Sunday live confirmation).

- **Roster: 664 people** — union of the 119th Congress (540 served) and the
  incoming 120th (535 named): 411 in both, 124 in the 119th only, 124 in the
  120th only, 5 with 120th membership unknown.
- **Career money (FEC filings, cycles 1980–2026, source of truth = FEC bulk
  files; OpenSecrets cross-check only):** individual contributions
  $8,763,847,353.73; corporate PAC $972,228,584.00; AIPAC PAC direct
  $109,040,065.96 (earmark transmitted $191,573.00 — the pas2-identified subset only;
  see methodology §2); UDP independent
  expenditures supporting $42,415,003.76. Pro-Israel PAC direct (career)
  $147,959,436.30; transfers from authorized committees $1,063,335,318.41,
  transfers to $192,913,118.13 (both de-duplicated, methodology §8 item 25). **Complete picture (Nov 12):**
  self-funding $453,274,533.68 (contributions $127,959,956.91 + loans
  $325,314,576.77); total receipts $13,123,758,383.28; total disbursements
  $12,119,674,234.67; cash on hand (latest-cycle sum) $1,011,890,622.93;
  other-committee contributions $1,568,735,747.00 (party $12,452,000;
  leadership $232,556,005; labor $293,658,668; trade $476,385,811;
  membership $220,580,356; cooperative $30,134,616; unclassified
  $302,968,291); ALL independent expenditures 2022–2026 $3,842,257,481.18
  (support $1,490,363,373.56 / oppose $2,351,872,876.19).
- **Ranking:** total accepted (career) = individual + corporate PAC + AIPAC
  PAC direct; UDP excluded, ranked separately. Top 10: Warnock $316.4M,
  Ossoff $295.7M, Kelly $242.1M, Brown $201.0M, Cruz $154.2M, Talarico
  $139.8M, McConnell $123.7M, Schumer $117.7M, Schiff $110.9M, Baldwin
  $104.7M. Five new rank columns: self-funding (Scott $89,994,251.12 #1),
  all-IE support/oppose/total (Talarico $259,873,813.32 total #1),
  other-committee total (Pallone $17,794,814 #1).
- **UDP opposition credit (phase-split, Nov 12, 2026):** $48,421,886.44 credited
  to the single UDP-backed candidate in 17 race-phases (Stevens $20.48M,
  Latimer $9.87M, Bell $7.70M top). The $20,903,437.57 spent opposing El-Sayed
  in MI-Sen 2026 now splits by phase: $20,139,904.21 to Stevens (primary),
  $763,533.36 to Rogers (general, non-roster). Total UDP benefit roster-wide:
  $90,836,890.20. Stevens is the #1 UDP beneficiary at $34,858,462.88 and the
  dirtiest in 2026 at $31,025,889.44. Each person's drill-down on the site
  shows the credit phase by phase.
- **2026 layer:** per-cycle 2026 columns (individual, corporate PAC, AIPAC
  direct, UDP support, UDP opposition credit, UDP benefit, dirty, clean,
  dependence share — plus the ten new 2026 columns: self-funding, candidate
  loans/contributions, total receipts/disbursements, cash on hand,
  other-committee total, all-IE support/oppose/total); party-by-chamber
  breakdown for the 120th; clean-money view; 2026 primary-target list (House
  Democrats by dirty_2026: Boafo $5,745,013; Bell $3,446,668; Aguilar
  $1,359,750; Jeffries $1,259,000; Clark $1,166,250).
- **Clean counts (Strict, `clean_2026`, post net-negative fix):** career-clean 58 incoming House members.
  Verified-clean in 2026: **69 of 435** incoming House (66 D,
  3 R); 12 incoming Senators (11 D, 1 I). Headline verdict (term, since last election):
  **77 of 535** verified clean in the 120th — 69 House (66 D, 3 R), 8 Senate.
  **Tolerance presets (Balanced is the default):**
  not-dirty in the 120th 170 of 535 under Balanced, 203 under Lenient;
  AIPAC/UDP flag 299 in the 120th (390 roster-wide). Every clean / not-dirty figure is labeled
  with its preset — see methodology §14.
- **Design guide:** `architecture.md` (one canonical JSON dataset; stable
  FEC-ID keys; raw/staging/mart/presentation layers; idempotent re-runnable
  pulls; versioned snapshots; exact money; per-cycle first-class grain;
  outcomes as a separate table; app-ready seams).
- **North Star:** expose the effect money has on politics — money breakdowns,
  election outcomes, public perception (polling), behavior in session
  (votes, signals, priorities), follow-through on campaign promises and how
  funding shapes platforms — as a voter guide for 2028.
- **Methodology:** `methodology.md` documents every definition, source, and
  limitation, including the $451,776,015.34 weball double-count correction
  (32 persons, 90 person-cycle groups) and the UDP reconciliation gap
  (+0.49% vs OpenSecrets 2024, unresolved).
- **Known blind spot — self-funding — FIXED Nov 12 by the
  complete-financial-picture build (below).** The tracker never pulled
  candidate loans or contributions, so self-funders were understated — 474
  people self-funded something, 61 over $1M, and 17 whose self-funding
  EXCEEDS their total_accepted (Rick Scott $90.0M self vs $28.7M accepted;
  Thanedar $17.5M vs $2.1M; Constantino $17M vs $0). The verification script
  checks the dataset against its own definitions and would NOT have caught
  this. The build added self-funding as separate columns (never blended into
  total_accepted), plus topline, other-committee, all-IE, ten new 2026
  columns, five new rank columns, and the freshness layer.
- **Corrections applied Nov 12:** clean-in-2026 is 67, not 69 (Russell Fry
  took $338k corporate PAC + $10k AIPAC in 2026); Wesley Bell's 2026
  individual total is $3,221,101.71, not $0 (real $0-individual gaps are
  Melissa Bean and Hilda Solis, $3,500 corporate each); Elaine Luria's
  clean_2026 set to null (unverified — no 2026-coverage weball row under her
  linked candidate ID), excluded from the verified-clean count — and the
  original premise corrected: she DOES have 2026 entries under the stale
  linked ID (other-committee $85,610; all-IE support $685,786.28), and her
  real 2026 campaign is unlinked ID H6VA02198 (C00926303, receipts
  $8,044,063.94); linking it is a roster change, not done unilaterally.
  Anthony Constantino verified clean **with evidence** (2026 self-funding
  loans $14.4M, coverage 10/14/2026; all-IE 2026 $459,491.94 support /
  $3,721,257.82 oppose) — the counts return to **67 House / 77 total**,
  correcting the 66 / 76 figures recorded in MEMORY.md and the intro page
  (the dataset itself always said 67). A later change the same day excludes
  members who ran unopposed in 2026 from verified-clean (Pressley MA-07,
  Jacobs CA-51, Radewagen AS — no opponent with receipts over $0 in
  weball26; King-Hinds is contested — MP race filed under district 01, not
  the roster's 0 — and stays verified-clean), bringing the counts to
  **64 House / 74 total**. Curtis 2024 dedup extended to weball
  cols 6–9 (kept-minus-dropped $107,207.83 exactly; roster receipts
  −$5,640,855.75, disbursements −$5,239,012.32, transfers-from
  −$1,261,797.03, transfers-to −$3,300.00; only Curtis's row changed).
  The $21,231.43 all-IE row-sum gap resolved exactly (blank-`sup_opp`
  rows). The $1,004.53 F24 residual reconciled (Aug 3 F3X row, pre-window).
- **Codification — DONE Nov 12, ~10:40 AM EST; step list SUPERSEDED** (the
  current steps are `STEPS` in `receipts/rebuild.py`). The whole pipeline is
  scripted and one command rebuilds the dataset: `python3
  receipts/rebuild.py` (build_roster → apply_fec_lookup → pull_money →
  pull_udp → apply_dedup → pull_self_funding → pull_other_committees →
  pull_all_ie → compute_opposition → merge_dataset →
  compute_ranking → compute_2026 → verify_dataset). `receipts/validate/verify_dataset.py`
  runs 93 standing audits (per-cycle sums for every column family,
  roster totals vs methodology, all 12 rank columns, clean counts and
  the generalized clean rule, 2026 columns, opposition, dedup,
  CSV↔JSON agreement, row order). Verified in a fresh clone with staged
  bulk data: the rebuild reproduces the committed dataset **byte-identically**
  (csv md5 f346fca949d1c160317f2f1b45100273, json md5
  48c2a2146523ef9aa1c4f11ac3d361a7), every intermediate byte-identical, all
  93 audits passing. The verifier checks the dataset against its own
  definitions — it cannot catch a missing money dimension (see the
  self-funding blind spot below).
- **Repo restructure — DONE Nov 12; layout SUPERSEDED** (`src/` became the
  `receipts` package, PR #19; current layout in AGENTS.md §3). Staged `src/` (`common/` config
  loader, `ingest/` pulls, `transform/` roster/dedup/merge/ranking/2026,
  `validate/` audits, `receipts/rebuild.py`); `data/` (`raw/` gitignored bulk,
  `source/` committed inputs, `intermediate/` gitignored regenerable
  staging, `snapshots/` dataset states, `evidence/` one-off API dumps);
  `research/` for notes and logs; `docs/` holds the generated static site
  (`index.html`, from `receipts/site/build_site.py`);
  dataset stays at the repo root. Full rebuild after the move reproduces
  the dataset **byte-identically** (same md5s as above), all 93 audits
  pass. Future direction (not built): data eventually lives outside the
  repo in a database, not in git — all data access goes through the
  `config.yaml` paths layer so that move is a config change.

## Running / next, in order

1. **Complete-financial-picture build — DONE Nov 12.** Whatever the FEC
   reports, the tracker now covers it: (1) self-funding columns — candidate
   contributions, candidate loans, loan repayments, debts owed (career +
   per-cycle); (2) topline — total receipts, total disbursements, cash on
   hand (latest cycle); (3) all other-committee + party-committee
   contributions, not just corporate PACs (Lamb's $129k gap — pas2-derived
   $96,500 + $32,650 pending reconciliation, methodology §8.17); (4) ALL
   independent expenditures for/against each person, not just UDP —
   filtered to registered committees + identified candidates (IE files
   contain tens of billions in bogus filings; CLF's $199.2M 2026 /
   $105.5M 2024 excluded — it files `cand_id` blank systematically);
   (5) freshness layer — FEC API + 48-Hour Notices (Form 6) + 24/48-hour
   IE reports, with a pre-election refresh cadence (first live run:
   Constantino's $1M Oct-29 loan; UDP vs El-Sayed F24 $20,903,437.57);
   (6) transfers between authorized committees. New columns shown
   separately, never blended into total_accepted. Re-pull bulk mid-Dec
   (post-general, due Dec 3) and Feb (year-end, due Jan 31, 2027).
2. **Static site — DONE Nov 12, LIVE the same day.** `docs/index.html`
   generated from the canonical dataset (see "What is built"). Craig
   enabled GitHub Pages (publishing source `docs/` on `master`) and the
   site is public at https://craigsochocki.github.io/the-receipts/.
   The tracker artifact stays the private version until he says to publish.
3. **Ad spending — research DONE Nov 12; Google build BLOCKED on GCP
   access.** Google first (BigQuery public dataset
   `bigquery-public-data.google_political_ads`, no approvals; join is
   direct via FEC IDs), Meta second (needs Craig's personal ID
   verification, cannot be delegated). TV deferred (no structured source;
   FCC files are PDFs). Needs a Google Cloud project + credentials —
   Craig sets it up or the build stays queued. Five decisions queued for
   Craig: Google-first order, Meta v1 scope, midpoint rule (geometric
   recommended), backfill before 2026 (recommend 2026 only), TV parallel
   or deferred.
4. **Phase 2 — every 2026 candidate (~4,371 FEC candidate IDs), no spending
   threshold,** with primary/general outcome flags (won primary, won
   general, lost, uncalled, runoff) and the same money columns. Good filters
   so the long tail doesn't bury interesting races.
5. **Later layers (North Star):** polling/perception; voting behavior
   (roll calls, sponsorships, priorities); promises vs. reality
   (follow-through scoring, how funding shapes platforms); synthesis into
   the 2028 voter guide.
6. **Code-quality pass — DONE Nov 24 (PRs #36–#43).** Typed lazy
   `settings()`; one home per clean/dirty rule (`receipts/domain/`, with
   an agreement test for the audit's copy); store/ and transform/ split
   into pure read → compute → check → write functions; both verifiers
   split into one module per topic (`receipts/validate/audits/`,
   `receipts/site/checks/`), their typed-in figures moved to
   `baseline.json`; site JS escapes every attribute; reference docs
   figure-free (test-enforced); onboarding tour in `onboarding/` and kept
   current by test; `rebuild.py` runs its steps in one process. Ratchets:
   complexity and maintainability debt lists are empty, coverage floor
   55%. Dataset byte-identical throughout (csv
   6ada15a535ce1865b9485ff2f2b4ebbf, json f5b46dbcb954c4443c4fa9edb81797c1).
   **Slimming pass — Nov 24 (PRs #46–#57).** Dataset backups out of git;
   one-line docstrings; the site smoke test runs in headless Chromium
   (Playwright) instead of a hand-built DOM; the site's string checks
   cut to data, pins and typed-figure scans; freshness refactored (shared
   `/filings/` scan, exact-cent sums) and its pre-flight gate retired;
   audits call the domain rules (the duplicate copy and its agreement test
   are gone); one career-clean rule with all four dirty sources (pipeline
   and audit had used three, the site four; no figure moved); mypy covers
   all of `receipts/`; logging replaces `print()`; enforced dbt contracts
   on the marts. Dataset byte-identical throughout.
   Follow-ups done the same day: the maintainability debt list is empty,
   the row audit derives folded roster entries from shared FEC IDs, and
   the double-count record's figures moved from a dbt test name into
   `baseline.json`. Open items, none blocking:
   - `receipts/store/models.py` closes dbt-duckdb's connections through
     `DuckDBConnectionManager.close_all_connections()`, an adapter
     internal; a dbt-duckdb upgrade can break it. If it does, the
     rebuild stops at the step after dbt with a DuckDB connection error,
     never with wrong figures.
   - The freshness gate is retired; restore `receipts/ingest/pull_gate.py`
     from git history if `--all` is ever scheduled.
7. **Corporate-PAC classification — PARTLY DONE (Craig, Nov 25).** The corporate rule
   trusts the FEC's self-reported organization code, which is noisy both ways. Two reviewed
   overrides now apply (`config.yaml` `committees.class_overrides`): NEA's union PAC → labor
   (coded corporate in 2024 only) and Democracy Engine, a conduit for individuals' earmarks →
   other_unclassified. They moved $1,812,745 out of career corporate PAC ($1,310,000 to labor,
   $502,745 to unclassified); Sanders, Fetterman and Brooks became clean on their latest
   election, Schiff Strict-clean, and Brooks's 2026 verdict flipped clean. The rest of the
   reviewed list of 69 committees (associations, clubs and cooperatives coded corporate; some
   law and accounting firms not) is in `research/corporate-classification.md` and not adopted.
7. **Pro-Israel PAC money — PARTLY DONE (Craig, Nov 25).** New columns
   `pro_israel_pac_career`, `pro_israel_ie_support_career` and `pro_israel_per_cycle`:
   direct contributions and supporting IEs from Track AIPAC's published list of pro-Israel
   PACs (`data/source/pro_israel_pacs.csv`, `research/pro-israel-pacs.md`). Shown
   separately, not in dirty money (whether it counts is still Craig's call). OPEN: bundled
   conduit checks (J Street's are the largest) are in no bulk file — only the FEC API has
   them, as each PAC's Schedule B by recipient committee; Craig chose to skip them for now.
   Not reproduced: Track AIPAC's donor-matching layer.
7. **Square-one re-derivation — DONE Nov 26, on branch `square-one-rederivation` (PR not
   opened).** The tracker re-derived from scratch, independent of the DuckDB store and the
   committed dataset: fresh stdlib parsers for pas2, weball, cm and IE bulk files
   (`receipts/square_one/`, CLI `python3 -m receipts.square_one.derive`, output
   `data/intermediate/square_one/derived.json`), plus completeness audits that fail loudly
   on a zero column, implausible earmark shares, and live-FEC / Track AIPAC spot checks.
   The conduit merge (methodology §8 items 22–23) substitutes FEC API Schedule B figures
   for cycles 2022–2026: AIPAC career direct rises by about $101M under either JFC variant
   (variant A counts JFC shares, variant B excludes them; only Crane and LePage differ
   between variants), pro-Israel direct by about $117M (B) / $123M (A). Counts, recomputed
   with the repo's own rules: cycle flag 231 → 258 (A) / 256 (B), Strict clean 83 → 81,
   Balanced not-dirty 201 → 189 / 191; term flag 270 → 299 / 297, Strict clean 79 → 77.
   The shared-committee transfer dedup (§8 item 25) generalizes the Barr case to 29
   people and removes about $21M of double-counted transfers-from. Full reconciliation
   in `research/square-one-reconciliation.md`: 130,944 figures checked, 2,045 differ, all
   in the six corrected fields — every other figure reproduces the dataset to the cent,
   including the baseline counts. Bugs found and fixed along the way: the transfer
   kept-choice letter mismatch, the §8/transfer double-zeroing, the all-IE total dropping
   blank-direction rows, and the Ryan pilot figure (+$5,000 → $0, and the money doesn't
   attach to him under roster linkage at all). OPEN: the full roster-wide API pull needs
   the registered key (December run, CI with the secret) — it fills the 53 missing 2022
   files and resolves the ambiguous names by recipient committee ID; the Latimer and
   Collins residuals vs Track AIPAC stay documented-unknown; the JFC decision is made —
   variant A is the headline (JFC shares count as direct, decided Nov 25); the Barr
   wider double-count, and the Ryan/Luria roster links are still Craig's calls.
   **APPLIED Nov 26, on branch `apply-square-one-figures` (PR not opened).** The
   corrected figures (variant A) are now the committed dataset, applied as a build step:
   the derivation regenerates `derived.json` on every rebuild and the store steps
   substitute the six corrected fields before the per-person rollup; the verifier passes
   with the new dataset as the baseline, and an independent per-person check
   reproduces the derivation's AIPAC, pro-Israel and transfer figures to the cent on
   all 664 rows. Dataset md5s: csv 4a591e983fcb84d41baa068e3c438fd6, json
   5ab50a18f7b4030246ae3a44314c0dee, cycles f940a22ecbd65fa0a767aaa15b0e8180.
   Headline counts (variant A): term flag 299 (was 270), Strict clean 77 (was 79),
   Balanced not-dirty 170 (was 183), Lenient not-dirty 203 (was 224); 2026-cycle flag
   258 (was 231), Strict clean 81 (was 83), Balanced not-dirty 189 (was 201),
   Lenient not-dirty 234 (was 253). Two fixes landed with the apply: the AIPAC/UDP
   flag now takes precedence over the net in the clean verdict (a flagged member is
   never clean even when refunds elsewhere make the net negative), and transfers are
   deduped in every cycle, not just the API cycles (the dataset's transfers were
   $7.45M / $2.81M high across 19 people from pre-2022 double-counted views). The
   earmark column stays at its pas2 values — it is the pas2-identified subset only and
   understates transmitted earmarks under the corrected headline; the December
   row-level pull is the moment to correct it. The memo layer stays undecided.
   UNVERIFIED locally: the Playwright runtime smoke test — no browser binary exists in
   this environment and the install fails, so it must run in CI.
8. **Headline verdict between elections — DONE (Craig, Nov 25).** The headline judged a
   member on their latest election's cycle alone, so a senator's off-year money (raised
   toward the next race) never counted. It now judges that cycle and every cycle since as
   one term (`receipts/domain/term.py`, methodology §14b); the site's default view is
   "Since last election".
7. **Cycle-neutral tracker — IN PROGRESS (Craig, Nov 24).** 2026 is just the
   current cycle; past cycles and 2028 must work the same way. Decisions:
   per-cycle records for every career cycle (one per person per cycle);
   a person's headline verdict comes from the current cycle if they are up,
   else the most recent cycle they were up, decided by the seat schedule
   (House every cycle, Senate by class, plus specials); the site gets a
   cycle picker, computed cycle labels and "targets for the next cycle".
   Phases: (1) no literal years in code — DONE; (2) per-cycle records
   added beside today's columns — DONE (JSON `cycles` + cycles CSV); (3) the headline verdict rule — DONE as new
   columns (`verdict_cycle`, `clean`, `dirty`, tiers); the site switches to them in (4); (4) the site — (4a) DONE: cycle picker (Latest election + each cycle from `cycles.picker_start`), every surface reads the picked cycle, computed labels, default still the current cycle; (4b) DONE pending Craig's review: the site opens on Latest election, and one "Primary targets — <next cycle>" tab (any party, seat up next cycle, dirty in the latest election; `receipts/domain/targets.py`) replaces both targets tabs; still typed: the filing-deadline dates in the cutoffs note; (5) the `*_2026`
   columns and the roster's `*_119`/`*_120` fields replaced by the
   per-cycle and per-Congress records — schema change, needs Craig's
   review; (6) methodology and tour rewritten cycle-neutral.
7. **Scrollytelling site (decided with Craig, after cycle-neutral 4b):**
   NYT-style pinned-chart stories, in plain JS + SVG (no libraries).
   (a) Front door: one pinned field of every incoming member as a dot;
   text steps regroup it, verdict first: everyone in grey → clean vs
   dirty (latest election) → lined up by dirty money, top member called
   out → by party → by chamber → the next cycle's primary targets → find
   your member (their dot glows and opens their story). (b) Member
   story: a pinned cycle-by-cycle bar timeline, with steps for the
   verdict and why → receipts by cycle, dirty share highlighted → who
   funds them → outside spending on their races → their seat next
   cycle; the full tables follow. Explore stays the tabbed data tool.
   Each lands as its own PR. Roadmap: move to Scrollama + D3 later. (a) built
   (`receipts/site/templates/story.js`): the front door is now hook → story → finder →
   data; the story replaced the dirtiest-five, definition, clean-count and composition
   chapters (Craig, Nov 25). (b) not started.
8. **Public sharing:** the site is live and public by Craig's go-ahead
   (Nov 12, GitHub Pages on `docs/`). Nothing beyond the live site goes
   public without his explicit go-ahead.
9. **New site rebuild — IN PROGRESS (branch `new-site-rebuild`, base `fbd7a37`, PR #75 merged Nov 27).**
   The single-page site becomes three pages: the Story (`/`, precomputed aggregates embedded),
   Explore (`/explore`, the full dataset embedded) and Methodology (`/methodology`, the nerd box).
   Three workers in separate clones (Story, Explore, Methodology) so nobody collides; the
   coordinator integrates the commits and pushes — no worker pushes. This worker's part: the
   Methodology page (`receipts/site/templates/method.html` + `method.css`, body fragment for the
   shared shell, no scripts, every figure a `%%TOKENS%%` substitution) and the docs that describe
   the new site — methodology.md §17 rewritten for the chamber-separated waffles (party split
   first in contiguous blocks, flagged overlaid after as the lighter tint of the member's own
   party colour, ringed in full party colour, no amber, verdict by flag + word never colour
   alone; the old clean-solid / dirty-black encoding and Senate state tiles are gone), the §14
   targets pointer now points at Beat 6 + Explore, README and AGENTS.md (§3, §8) updated for
   the three-page build and CI check, and the onboarding tour updated for the new embed model
   (Explore embeds all 664 rows; the Story embeds precomputed aggregates from the same dataset)
   with Soto's worked-example figure re-verified against the dataset ($310,236.17 holds).
   Dataset untouched and byte-identical throughout (csv md5 4a591e983fcb84d41baa068e3c438fd6,
   json md5 5ab50a18f7b4030246ae3a44314c0dee, cycles md5 f940a22ecbd65fa0a767aaa15b0e8180,
   verified before and after). Open items below are carried forward unchanged — none dropped
   by this change. Still open, for the coordinator: wire the Methodology page's new tokens
   (`%%BALANCED_CORP_AMOUNT%%`, `%%BALANCED_CORP_SHARE%%`, `%%LENIENT_CORP_AMOUNT%%`,
   `%%LENIENT_CORP_SHARE%%` from the config tolerance presets, `%%NEXT_FEC_UPDATE%%` — no config
   source exists for it yet) into `build_site.py`, and update `verify_site.py` and `ci.yml` to
   check all three generated pages.

## Open questions

- Phone story narration — OPEN Dec 1, 2026. On a phone a step activates
  when its card's top crosses mid-screen, which is still behind the
  pinned chart, so in beats 1, 3 and 4 the active card is mostly hidden
  under the chart (a fade softens the edge). Holding the card still
  (PR #90) fixed that but froze the screen and stuttered on Craig's
  iPhone, and was removed. Next: on phones, activate each pinned beat's
  steps at a line just below its chart and size the steps to the room
  there; the phone scrub checks in `receipts/site/checks/runtime.py`
  assume mid-screen activation and move with it. Confirm with an iPhone
  screen recording. Also open: the `waffle_flag` card is too long to read
  beside the chart on a phone, and the top bar takes about a fifth of a
  phone screen.

- Method follow-ups moved out of `methodology.md` on Nov 23, 2026, when it
  became figure-free (evidence in `research/methodology-evidence.md`):
  - FEC API rate-limit raise to 120 calls/min (7,200/hour), requested from
    apiinfo@fec.gov — pending; a full ungated freshness `--all` cannot finish
    inside one hourly window on a standard key until it is granted.
  - Stage the 2010–2020 IE files, so all-IE "career" covers more than
    2022–2026 (methodology §8 item 20).
  - Repeat the 17Z refund check against `oth` for 2022 and 2026; it was run
    for 2024 only (§8 item 10).
  - Name-based attribution for systematic blank-`cand_id` IE filers such as
    Congressional Leadership Fund (§8 item 19).
  - Unresolved residuals: AIPAC 2024 and UDP 2024 vs OpenSecrets (§8 items
    5–6), and the Scalise-type negative other-committee residual (§8 item 18).
  - Elaine Luria's real 2026 campaign (`H6VA02198`) is unlinked, so she stays
    unverified; linking it is a roster change and Craig's call (§14).
- Freshness F24 gap — CLOSED Nov 12, pending live confirmation on the Sunday
  Nov 15 scheduled run. A bare `pull_freshness.py --all` — the form the
  scheduled refresh runs — used to run NO F24 sweeps, because the driver's
  `f24_targets` list (`receipts/ingest/pull_freshness.py:184`) was
  `args.f24_candidate or args.person`, empty unless `--person` /
  `--f24-candidate` was given. The driver now also runs committee-only F24
  sweeps for six config-listed spender committees on every `--all` (top 5 by
  2026 roster-targeted IE — NO GOING BACK PAC, WinSenate, HMP, TEXAS PAC,
  DEFEND AMERICAN JOBS — plus UDP by design; `config.yaml`,
  `freshness.f24_committee_sweep`, cycle 2026 only), attributed to roster
  people by candidate_id with non-roster rows summed separately, into a
  top-level `committee_sweeps` list in the snapshot — never merged into
  dataset totals. A standalone `--f24-committee-sweep` mode runs just the
  sweeps. No workflow change was needed (it already runs bare `--all`). The
  first live confirmation is the Sunday Nov 15, 2026 scheduled run: check
  that the snapshot artifact carries `committee_sweeps` with six entries.
- Freshness pre-flight gate — ADDED Nov 12, pending live confirmation on
  the Sunday Nov 15 scheduled run. `pull_freshness.py --all` is now gated
  by default (`receipts/ingest/pull_gate.py`): one global `/filings/` check per
  family (F6, F24, F3) decides who gets refreshed; state in committed
  `data/source/freshness_state.json`, seeded at the window start
  2026-10-15 for all families (the Nov 12 snapshot covered only two
  persons, so it is not a roster-wide baseline). A gate error falls back
  to the full run, never to a skip. No workflow change (bare `--all` gets
  the gate automatically); `--no-gate` forces the full run. On Sunday
  check the snapshot artifact's `gate` record: `calls_used`,
  `affected_person_keys`, and whether the state file advanced.
  **Nov 23: the gate had never gated.** `check_family` called an
  `api_get` that `pull_gate` never imported, so every gated `--all`
  logged a gate error and ran in full (safe, never a skip). Fixed in #34;
  replayed on recorded responses a gated `--all` drops from 3,028 calls
  to 23. Still unconfirmed live: no workflow runs the freshness layer and
  no registered key has run it since.
- Add the 16 members who served in the 119th but left before Nov 2026
  (Vance, Rubio, Graham, D. Scott, Turner, Grijalva, Connolly, Green,
  Sherrill, Greene, LaMalfa, Gonzales, Swalwell, Cherfilus-McCormick,
  Mullin, Waltz)?
- Refreshes: 120th leadership after Nov 18–19, 2026 elections; TBD seats
  (Alaska ranked-choice tabulation Nov 18, certification ~Nov 25; LA-06
  runoff Dec 12; California certification Dec 11); re-pull once the 2026
  cycle closes (current 2026 money is partial — pas2 through Sep 30,
  2026; weball through Oct 14, 2026; IE data through Oct 31, 2026).
- Data sources: FEC is the spine for disclosed federal money; other
  spending needs other sources (dark money, FCC/Meta/Google ads, state
  disclosure via FollowTheMoney.org, lobbying via Senate Lobbying
  Disclosure). OpenSecrets is a cross-check, not a primary source.
