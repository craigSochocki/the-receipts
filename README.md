# The Receipts

Show the money behind politics — who funds every member of Congress, and what
that money buys. Audit-first: every number traces back to an FEC filing, and
the method for every column is written down in `methodology.md`.

**New to the code?** Open `onboarding/index.html` in a browser: a start-to-finish
tour of the pipeline that follows one real contribution from the FEC file to
the site.

## What you get by cloning

The finished dataset is already here: `congress-money-tracker.csv` /
`.json` — one row per person in the 119th Congress plus the incoming 120th, career
money, rankings, and 2026-cycle clean/dirty flags. You don't need to build
anything to explore it. The static site (three pages under `docs/` — the Story, Explore, and Methodology — see
"Static site" below) is generated from that dataset and is live at https://craigsochocki.github.io/the-receipts/ (GitHub Pages, publishing source `docs/` on `master`, enabled by Craig).

## Quick start

```sh
git clone https://github.com/craigSochocki/the-receipts.git
cd the-receipts
python3 --version   # 3.10+, tested on 3.12
pip install -r requirements.txt  # installs the repo as a package, plus pyyaml, pandas, duckdb
```

### Updating the pinned versions

`constraints.txt` pins every package to the exact version CI installs,
because a new pandas, DuckDB or dbt release can change the output and
break the byte-identical rebuild. To move to newer versions, in a fresh
Python 3.12 virtualenv:

```sh
pip install -e .[test]                      # no constraints: newest allowed versions
pip freeze --exclude-editable > constraints.txt
python3 receipts/rebuild.py                 # must still reproduce the committed dataset
```

Land it as its own commit; if the rebuild differs, a version changed the
output, so stop and find which one.

Or run `./init.sh` — it does the venv, the bulk download, the rebuild, and the site in one go.

## Rebuild from scratch

One command rebuilds the committed dataset end to end:

```sh
python3 receipts/rebuild.py
```

It runs the full pipeline in order — `build_roster` → `apply_fec_lookup`
→ `build_store` → `run_history` → `models` silver (dbt) → `square_one.derive` →
`resolved_spending` → `other_committees` and `all_ie` (diagnostic
reports) → `models` marts (dbt: accepted, UDP, self-funding, other-committee,
all-IE, opposition and pro-Israel money, then the marts) →
`build_dataset` (merge → ranking → 2026, written once) → `primary_targets` →
`verify_dataset` —
and backs the current dataset up to
`data/snapshots/congress-money-tracker-pre-rebuild-<timestamp>.csv/.json` first.
It fails fast with a clear message if the FEC bulk data isn't staged,
or if the staged data is not the snapshot the baseline was recorded
from. A fresh stage of the pinned snapshot must rebuild the committed
dataset **byte-identically**, with every audit in `verify_dataset.py`
passing; CI checks both on every pull request.

### Pinned snapshots and the baseline

The FEC updates its bulk files **in place** — same URL, new contents —
so "rebuild from FEC bulk" means different inputs on different days.
The committed dataset is therefore tied to one **pinned snapshot**:

- A snapshot is an immutable GitHub Release (`fec-bulk-<date>`) made by
  the "FEC snapshot" workflow: the raw files exactly as the FEC served
  them, `SHA256SUMS`, and `PROVENANCE.tsv` (URL + Last-Modified).
- `./fetch_snapshot.sh` stages the snapshot named in
  `data/source/baseline.json` (`_snapshot`), verifying every checksum
  (about 315 MB down, ~1.7 GB on disk).
- `data/source/baseline.json` holds every data-dependent figure the
  pipeline checks itself against — roster totals, clean/tier counts,
  named spot cases, and what the public page says (`site.*`). No such
  figure is typed into a script any more (`receipts/common/baseline.py`).

**Accepting new FEC data** is a reviewed change, never an automatic one:

```sh
# 1. run the "FEC snapshot" workflow (Actions tab) -> new fec-bulk-<date> Release
./fetch_snapshot.sh fec-bulk-<date>
# 2. set data_as_of in config.yaml to that date, then
python3 receipts/rebuild.py --rebaseline   # records every figure, rebuilds + verifies the site
git diff data/source/baseline.json    # 3. the review: every figure that moved, old -> new
```

`./download_bulk.sh` still fetches the **live** FEC files (it skips
`oppexp`, which no script reads) — that is what the snapshot workflow
runs — but a live download is unpinned, and `receipts/rebuild.py` refuses to
check it against the baseline. See `research/bulk-inventory.md` for the
exact `curl` commands. The
full staged set including `oppexp` is 838 MB of zips, ~5.9 GB on disk
with the extracted files. Layout the scripts expect:
- `weball/weballYY.txt` (1980–2026), `cm/<cycle>/cm.txt`,
  `pas2/<cycle>/itpas2.txt`
- `ie/<cycle>/independent_expenditure_<cycle>.csv` (2022, 2024, 2026 only)

What each step does (each script documents its own rules in its header):
- `build_roster.py` — the 665-row roster from the vendored
  `data/source/legislators-*.yaml` files.
- `apply_fec_lookup.py` — enriches the roster with the committed
  `fec_lookup_results.json` (113 found, 7 found-manual, 1 not found) and
  the recorded manual notes in `data/source/manual_roster_notes.json`; writes
  `data/intermediate/roster_intermediate.json` and `data/intermediate/roster.json`.
- `store/build_store.py` — the silver store (DuckDB): every FEC candidate,
  committee and filing, with exclusions labeled rather than dropped.
- `store/models.py` — runs `dbt build` on `dbt/` in two passes: `silver`
  (views over the store's tables, before the money steps that read them),
  `marts` (tracked people, career money and ranks over the gold tables the
  money steps write to the store's `gold` schema), which the dataset is
  assembled from (`receipts/transform/assemble.py`). Every pass runs
  its tests (keys, allowed values, relationships, seat and term facts in
  `dbt/tests/`); a failed test stops the rebuild. To explore lineage and column docs:
  `RECEIPTS_STORE=data/store/receipts.duckdb dbt docs generate --project-dir dbt --profiles-dir dbt`
  then `dbt docs serve` with the same flags.
- `dbt/models/money/accepted_*.sql` — the roster's accepted money per
  cycle and career, with the recorded weball double-count removed and the
  corrected AIPAC figures from `gold.corrected_money` carried on each
  person's kept candidate ID; unit tests for each rule sit in
  `dbt/models/money/money.yml`.
- `store/resolved_spending.py` — outside spending by UDP and the listed
  pro-Israel PACs, with blank candidate IDs resolved by name, written to
  `gold.resolved_spending`; `dbt/models/money/udp_*.sql` sum UDP's support
  per person and write its notes.
- `dbt/models/money/self_funding_*.sql` — self-funding + topline from weball
  (candidate contributions/loans, loan repayments, debts owed by,
  total receipts/disbursements, transfers, cash on hand), per person per
  cycle and career, with the corrected transfers from `gold.corrected_money`
  carried on each person's kept candidate ID (`kept_ids.sql`).
- `dbt/models/money/other_committees_*.sql` — other-committee contributions
  per person per cycle and career (party, leadership, labor, trade,
  membership, cooperative, unclassified + earmark breakouts).
- `store/other_committees.py` — the other-committee diagnostics: what
  each file held, what was left out, and pas2 against weball col 26,
  `data/intermediate/other_committees_diagnostics.json`.
- `dbt/models/money/all_ie_*.sql` — ALL independent expenditures 2022–2026
  (every registered committee, not just UDP) per candidate and cycle, per
  person, each person's five largest spenders, and per cycle the
  roster-targeted split and the largest spenders the audits pin.
- `store/all_ie.py` — the outside-spending filter report: what each IE
  file held and what the filter left out,
  `data/intermediate/all_ie_per_cycle.json`.
- `dbt/models/money/spending_races.sql` / `spending_credits.sql` — opposition
  credit under the exactly-one-backed rule for UDP and each listed
  pro-Israel PAC; `opposition_*.sql` hold UDP's credited and uncredited
  races, `pro_israel_*.sql` the pro-Israel PACs' direct, supporting and
  credited money per person.
- `assemble.py` — the base dataset rows from the store: roster fields, the
  gold tables' money and notes, and the dbt marts' career totals and twelve
  ranks (folds the duplicate Kristen McDonald Rivet roster entry).
- `compute_2026.py` — the 2026 columns, clean/dirty flags, and the headline verdict.
- `primary_targets.py` — the next cycle's primary-target list from the published dataset:
  `data/intermediate/primary-targets.md` (incoming members, any party, by dirty money
  under the Balanced preset).
- `verify_dataset.py` — the standing audits; exit non-zero on any
  mismatch. It checks the dataset against its own definitions — it
  cannot catch a missing money dimension (see its header).

Options: `python3 receipts/rebuild.py --with-fec-lookup` runs the live
OpenFEC lookup instead of the committed results (needs `FEC_API_KEY`;
default is the committed file, so no API key is needed to rebuild).
`--skip-verify` skips the final audit run.

## Freshness — new money since bulk coverage

The bulk rebuild is the canonical dataset; it only moves when the bulk
files move. Between bulk pulls, `receipts/ingest/pull_freshness.py` reports late money
(Form 6 48-Hour Notices, F24 24/48-hour independent expenditures, and the
candidate-totals refresh) into `data/intermediate/freshness_snapshot.json` — labeled by
source and date, **never merged into the dataset totals**. See
`methodology.md` §16 for the routes, the cadence (daily in the final 20
days before an election, weekly in-cycle, event-driven after deadlines),
and how the routes were verified.

```sh
# Limited spot check (DEMO_KEY-friendly, a handful of calls):
python3 receipts/ingest/pull_freshness.py --person <person_key> \
    --f24-committee <committee_id> --f24-candidate <person_key>
```

A full refresh (`--all`) makes a call or more per roster person. DEMO_KEY is spot-checks
only and the driver refuses `--all` on it. A bare `--all` also runs
committee-only F24 sweeps for the config-listed spender committees
(`config.yaml`, `freshness.f24_committee_sweep`). Production needs a registered
api.data.gov key via the `FEC_API_KEY` environment variable
(`config.yaml` `fec_api`, default `DEMO_KEY`). A registered key is also
set as the `FEC_API_KEY` repository secret (added by Craig).

## Static site

Three pages, one build, for GitHub Pages. The Story (`docs/index.html`) is the
front door: findings only, with precomputed aggregates embedded. Explore
(`docs/explore/index.html`) is the data tool: search, filters, the full table
and member drill-downs, with the full dataset embedded. Methodology
(`docs/methodology/index.html`) is the nerd box: the flag rules, sources,
definitions, limitations and corrections. All three are **generated, never
hand-edited**: `receipts/site/build_site.py` fills the shared shell
(`shell.html`) and the three page templates (`story.html`, `explore.html`,
`method.html`, with their styles) from `congress-money-tracker.json` and emits
the pages. The Story embeds precomputed aggregates computed from the same
dataset; Explore embeds the full dataset in a compact positional encoding (a
column list plus an array of arrays), so the pages cannot drift from the
dataset. The old single-page artefacts — `page.html`, `tracker.js`,
`views.js` — are removed; their views live in the Story and Explore pages now.
A data refresh regenerates the site with one command:

```sh
python3 receipts/site/build_site.py     # regenerate docs/index.html, docs/explore/index.html, docs/methodology/index.html
python3 receipts/site/verify_site.py    # verify them against the dataset
```

`verify_site.py` decodes each embedded payload and checks it field-by-field
against the JSON, recomputes the headline figures and checks them
against `data/source/baseline.json` (row count, clean counts, top
total accepted, primary targets, career-clean), syntax-checks the page JavaScript with `node --check`, serves `docs/` locally and checks the pages
return 200, runs the runtime smoke test (`receipts/site/smoke_test.js`, run
inside the pages in headless Chromium by Playwright — renders the Story and
Explore, opens a drill-down, exercises the CSV path), and checks the generator is deterministic apart
from the generation timestamp. Any failure exits non-zero.

It also reads the Story on a phone and on a desktop, with motion and with
reduced motion: nothing pinned, no sideways scroll, each chart beside its
cards (desktop) or above them (phone), charts below the fold waiting for
their one reveal, and every chart fully shown once read. It loads Explore on
both screens too: no sideways scroll, every control a 44px tap target, and
the member drawer hidden until opened, then an overlay. With `--webkit` it
runs the phone checks a second time in Playwright's WebKit with the
iPhone 15 device profile (viewport, touch, pixel ratio, Safari user
agent). CI passes the flag; a rebaseline's
verify does not, so a machine without WebKit still rebaselines. That WebKit
is Safari's engine, not iOS Safari itself, so a pass on a real iPhone
stays the final check.

The JS rule mirrors (`termRecord`, `tierOf`, `dirtyUnderPreset`,
`tierWithoutFlag`, the cycle picker) have direct unit tests in `receipts/site/tests/`, run with Node's
built-in runner and no dependencies — they load the shipped template files
in a `vm` context with a stubbed document:

```sh
node --test "receipts/site/tests/*.test.mjs"
```

To preview locally: `python3 -m http.server --directory docs 8000`, then
open http://localhost:8000. The site is live on GitHub Pages (publishing
source `docs/` on `master`). Each page carries a visible "Data as of" stamp
— coverage end dates from `config.yaml` plus the build time — checked by
`verify_site.py`.

## Automation (GitHub Actions)

Four workflows in `.github/workflows/`:

- **`ci.yml` — CI on push and pull request to `master`.** Checks out the
  repo, sets up Python 3.12, installs `requirements.txt`, stages the
  **pinned** snapshot (`./fetch_snapshot.sh`), runs
  `python3 receipts/rebuild.py`, then **fails unless the rebuild reproduces
  the committed dataset byte-identically** (`git diff --exit-code` on
  `congress-money-tracker.csv` / `.json`), builds the site, **fails if
  any committed page (`docs/index.html`, `docs/explore/index.html`,
  `docs/methodology/index.html`) is not the rebuilt page** (timestamp
  aside), and runs `python3 receipts/site/verify_site.py`. No deploy step —
  GitHub Pages serves `docs/` on `master` automatically. The JS unit tests
  run in their own step after the type check
  (`node --test "receipts/site/tests/*.test.mjs"`).
  `permissions: contents: read`. It needs no secrets, so it is safe to
  run on pull requests, including PRs from forks.
- **`fec-snapshot.yml` — manual, and called by the refresh.** Downloads the live FEC bulk files once
  and publishes them as an immutable `fec-bulk-<date>` Release (raw
  files + `SHA256SUMS` + `PROVENANCE.tsv`). It does not touch the dataset.
- **`fec-archive.yml` — the run archive, on `master`.** When a push to
  `master` changes the dataset or the baseline (or by hand), it stages the
  pinned snapshot, rebuilds, checks the rebuild reproduces the committed
  dataset, and publishes every store table and dbt model as Parquet in an
  immutable `run-<snapshot date>-<commit>` Release (one tar plus
  `MANIFEST.tsv`: rows and sha256 per file, the commit and the snapshots).
  `python3 -m receipts.store.archive <tag>` writes the same archive locally
  to `data/archive/run=<tag>/`. Unpack several runs into `data/archive/` and
  `read_parquet('data/archive/*/main.person_money.parquet', hive_partitioning = true)`
  reads a table across runs, the run as a column.
- **`fec-refresh.yml` — weekly, Sundays 09:17 UTC (04:17 ET).** Also runs
  on demand (Actions → FEC refresh → Run workflow, or push a branch named
  `refresh-now`). It automates the reviewed path above:
  1. Snapshot today's FEC bulk and candidate files as Releases (through
     `fec-snapshot.yml`; a snapshot already taken today is reused).
  2. Stage both, set `data_as_of` to the snapshot date, and run
     `python3 receipts/rebuild.py --rebaseline` (rebuild, audits, site).
  3. If any baseline figure moved, push a `fec-refresh-<date>-r<run>`
     branch and open a pull request whose body lists every figure that
     moved, old next to new (`receipts/validate/baseline_changes.py`). Then
     start CI on that branch: a pull request opened by the workflow's own
     token does not trigger CI by itself.
  4. Close any older open refresh pull request as superseded.

  It never pushes to `master`. Merging changes the public site, so that
  is Craig's call, after re-judging `verification.coverage_end`; the
  workflow cannot judge those dates and leaves them as they were. A week
  in which no figure moved opens nothing. A failed rebuild or audit
  fails the run and opens nothing. Opening the pull request needs the
  repo setting Settings → Actions → General → "Allow GitHub Actions to
  create and approve pull requests"; without it the run fails with a
  link to open the pull request by hand.

**Pinned, not cached.** CI downloads the pinned snapshot Release on every run and verifies every sha256 — the inputs are identified by content, so there is nothing to go stale. Only the snapshot step downloads the live files.

**Freshness overlay — not scheduled.** `python3 receipts/ingest/pull_freshness.py --all`
(late money from the FEC API; never merged into dataset totals) ran only in the
retired `scheduled-refresh.yml`, which never completed a run. No workflow runs it
now; run it by hand with the `FEC_API_KEY` key (Craig registered it at
api.data.gov; it is also stored as a repository secret).
A full `--all` run makes more calls than a standard key allows per
hour, so expect HTTP 429s, which the fetch helpers retry with backoff
(limits in `config.yaml` `fec_api.retry`).
See `methodology.md` §16.

**Where to watch runs:** the repo's Actions tab —
https://github.com/craigSochocki/the-receipts/actions.

## Configuration

`config.yaml` at the repo root is the single source of truth for committee
IDs, cycles, paths, thresholds, and API settings. Change values there, never
in the scripts. Code reads it through `settings()` (`receipts/common/settings.py`),
which checks every key and type and stops the run naming any that is missing,
unknown or wrong; a new key is added to its classes too. Paths resolve relative
to the repo, so a checkout works from any directory on any machine.

## Layout

- `congress-money-tracker.csv` / `.json` — the dataset; `congress-money-tracker-cycles.csv`
  — its per-cycle records, one row per person per cycle
- `methodology.md` — definitions, sources, and every known limitation
- `architecture.md` — design, data model, North Star, and the gaps
- `STATUS.md` — where the build stands right now
- `receipts/` — the Python package: `common/` (settings, baseline,
  file writers), `domain/` (the rules), `fec/` (typed FEC readers),
  `store/` (DuckDB store and money steps), `ingest/` (FEC API pulls),
  `transform/` (roster, FEC lookup, dataset assembly), `site/` (page
  build and checks), `validate/` (standing audits), `rebuild.py` (the
  one command that runs it all)
- `dbt/` — SQL models over the store, and their tests
- `tests/` — unit tests (pytest)
- `onboarding/` — the codebase tour for newcomers (private; not served)
- `data/source/` — committed true inputs: legislators yaml, dedup record,
  manual roster notes, FEC lookup results
- `data/intermediate/` — regenerable staging files, **not committed**
  (gitignored; `receipts/rebuild.py` recreates them all)
- `data/snapshots/` — local dataset backups, **not committed** (git
  history holds every committed version)
- `data/evidence/` — one-off API dumps from spot checks
- `research/` — pull logs, verification notes, source research
- `data/raw/` — staged FEC bulk data, **not committed** (gitignored, ~6 GB,
  re-downloadable from fec.gov — see `research/bulk-inventory.md`)
- `docs/` — the generated static site (three pages: `index.html`,
  `explore/index.html`, `methodology/index.html`, from
  `receipts/site/build_site.py`; never hand-edited)
- `receipts/site/` — site generator (`build_site.py`), verifier
  (`verify_site.py`), runtime smoke test (`smoke_test.js`); page
  templates (`shell.html`, `story.html`, `explore.html`, `method.html`),
  page styles (`explore.css`, `method.css`) and page data builders
  (`story_data.py`, `explore_data.py`, `static_explore.py`)

## Pushing from the agent VM

The agent VM reaches GitHub through an egress proxy, which plain `git push`
sometimes trips on. Push with the proxy SSH command:

```sh
GIT_SSH_COMMAND="ssh -i /home/hatch/.ssh/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=/home/hatch/.ssh/known_hosts -o ProxyCommand='nc -X connect -x 198.19.0.1:3128 %h %p'" git push
git ls-remote origin master   # must match git rev-parse HEAD
```

The shell's `$HOME` is `/home/hatch`, but ssh resolves `~` from the passwd
entry (`/root`), so the `~` form of that command fails with "Host key
verification failed"; the absolute paths above (and in `~/.ssh/config`) avoid
it. If another ssh use still fails that way with `~/.ssh/known_hosts`
populated, copy it to `/root/.ssh/known_hosts` and retry, after checking the
key is GitHub's published Ed25519 (`ssh-keygen -lf`). A push that reports the
new ref and then fails on the `ls-remote` check with "Connection reset" has
already landed: retry the `ls-remote` alone.

## Ground rules

- One change per commit, each scoped to a single bit of functionality.
- FEC filings are the source of truth; OpenSecrets is the cross-check.
- Never blend AIPAC PAC direct money with UDP independent expenditures into
  one number — they are separate columns by design.
