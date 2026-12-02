# AGENTS.md — The Receipts

The shared operating model for every agent working in this repo — Muse
and Craig's VS Code agent alike. Read this file first when you open the
repo cold. It is the contract.

- `README.md` is the setup guide (clone, rebuild, layout).
- `methodology.md` is the definitions — every column, source, and
  limitation. If this file and `methodology.md` disagree on a
  definition, `methodology.md` wins.
- `architecture.md` is the design (data model, North Star, gaps).
- `STATUS.md` is where the build stands right now.
- **Docs describe; data records.** This file, `README.md`,
  `architecture.md`, `methodology.md`, `config.yaml` comments and code
  comments carry no result figures, named cases or dated history.
  Results live in `data/source/baseline.json` and the dataset, the
  evidence behind each rule in `research/`, and open items and history
  in `STATUS.md`. `tests/test_docs_have_no_figures.py` enforces it.

## 1. The job / North Star

Expose the effect money has on politics — money breakdowns, election
outcomes, public perception (polling), behavior in session (votes,
signals, priorities), follow-through on campaign promises and how
funding shapes platforms — as a **voter guide for 2028**.

This tracker is layer 1: every person in Congress and the money behind
them, from FEC filings: everyone who served in the 119th Congress or is
named to the incoming 120th, one row per person.

The ethos is audit-first: **show the evidence, never just the number.**
Every figure traces to an FEC filing, and the method for every column is
written down in `methodology.md`. A number without its definition
documented is not done.

## 2. Source of truth and git

- Remote: `git@github.com:craigSochocki/the-receipts.git`, branch
  `master`. This repo is the shared source of truth between agents and
  Craig's local clone.
- **Pull before starting work; push when done.** Check the remote for
  new commits first — another agent or Craig may have landed work since
  you last looked.
- **One change per commit, scoped to a single bit of functionality**,
  so the history stays auditable. A commit message names the one thing
  it does (`feat(merge): ...`, `fix(dedup): ...`, `docs(methodology):
  ...`, `data: ...`).
- **Never work the same files as another agent or human at the same
  time.** Coordinate through branches (e.g. `craig/<thing>`) or by
  stating what area you are touching, and wait for a running job in the
  same repo to finish and push before starting yours.
- Push from this VM needs the proxy SSH command — plain `git push`
  intermittently gets connection-reset by the egress proxy:

  ```sh
  GIT_SSH_COMMAND="ssh -i /home/hatch/.ssh/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=/home/hatch/.ssh/known_hosts -o ProxyCommand='nc -X connect -x 198.19.0.1:3128 %h %p'" git push
  ```

- **SSH home-dir split:** the shell's `$HOME` is
  `/home/hatch` but ssh resolves `~` from the passwd entry, which is
  `/root` — so the `~` form of the push command fails with "Host key
  verification failed". The command above (and `~/.ssh/config`) uses
  absolute paths for that reason. If some other ssh use still fails
  with "Host key verification failed" even though
  `~/.ssh/known_hosts` is populated,
  copy it over (`cp ~/.ssh/known_hosts /root/.ssh/known_hosts`) and
  retry; the server key is GitHub's published Ed25519
  (`SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU`) — verify with
  `ssh-keygen -lf` before trusting it. A push that prints
  `28b390f..xxxx master -> master` and then fails on the `ls-remote`
  verify with "Connection reset" has already succeeded — just retry
  the `ls-remote` alone.

- After pushing, verify remote master = local HEAD:

  ```sh
  git ls-remote origin master   # must match git rev-parse HEAD
  ```

## 3. Layout

Paths below are
repo-relative; `config.yaml` is the single source of truth for shared
values (committee IDs, cycles, paths, thresholds, API settings) — change
a value there, never in a script. Scripts resolve all paths from the repo
root via `settings()` in `receipts/common/settings.py`, never from an absolute path,
the current working directory, or at import time.

```
the-receipts/
├── AGENTS.md                  # this file — the agent contract
├── README.md, STATUS.md, methodology.md, architecture.md
├── config.yaml                # single source of truth for shared values
├── congress-money-tracker.csv / .json   # the dataset (stays at repo root)
├── congress-money-tracker-cycles.csv    # its per-cycle records, one row per person per cycle
├── receipts/               # the Python package
│   ├── common/                # settings, baseline, file writers
│   ├── domain/                # the rules, free of file formats: Money,
│   │                          # which committee money counts
│   ├── store/                 # silver tables (DuckDB, every FEC candidate and
│   │                          # committee) and the scripts that read them:
│   │                          # other_committees.py, all_ie.py,
│   │   │                          # resolved_spending.py;
│   │                          # models.py runs dbt; archive.py exports a run
│   ├── fec/                   # one typed reader per FEC bulk file
│   │                          # (weball, cm, pas2, independent expenditures)
│   ├── ingest/                # pulls from FEC bulk + API:
│   │                          # pull_f6, pull_f24, pull_freshness
│   ├── transform/             # build_roster, fec_lookup, apply_fec_lookup,
│   │                          # assemble, compute_2026, build_dataset
│   ├── site/                  # build_site.py fills the shared shell
│   │                          # (shell.html) and the page templates
│   │                          # (story.html, explore.html, method.html,
│   │                          # style.css, explore.css, method.css,
│   │                          # story.js) plus the page data builders
│   │                          # (story_data.py, explore_data.py,
│   │                          # static_explore.py) into docs/index.html,
│   │                          # docs/explore/index.html and
│   │                          # docs/methodology/index.html;
│   │                          # verify_site.py checks all three
│   ├── validate/              # verify_dataset.py — the standing audits;
│   │                          # run_history.py — the FEC input checks
│   └── rebuild.py             # the one command that runs the whole pipeline
├── data/
│   ├── raw/                   # staged FEC bulk (several GB), GITIGNORED,
│   │                          # re-downloadable — see research/bulk-inventory.md
│   ├── source/                # committed TRUE inputs: legislators yaml,
│   │                          # dedup-applied.json, manual_roster_notes.json,
│   │                          # fec_lookup_results.json, baseline.json,
│   │                          # pro_israel_pacs.csv, us_states_albers.json,
│   │                          # us_districts_albers.json,
│   │                          # run_history.csv
│   ├── intermediate/          # regenerable staging files, GITIGNORED —
│   │                          # rebuild.py recreates them all
│   ├── snapshots/             # local dataset backups, GITIGNORED
│   ├── archive/               # run archives as Parquet, GITIGNORED —
│   │                          # published as run-* Releases
│   └── evidence/              # one-off API dumps from spot checks
├── research/                  # pull logs, verification notes, source research
├── dbt/                       # SQL models over the store, and their tests
│                              # (dbt-duckdb; run by receipts.store.models):
│                              # models/silver over the FEC tables, models/marts
│                              # over the gold tables the money steps write
├── onboarding/index.html      # the codebase tour for newcomers; private, so
│                              # never under docs/ (GitHub Pages serves docs/)
├── tests/                     # unit tests for domain/ and fec/ (pytest)
└── docs/                      # the generated static site (index.html,
                               # explore/index.html, methodology/index.html,
                               # from receipts/site/build_site.py; never hand-edited)
                               # — live on GitHub Pages
```

- The dataset (`congress-money-tracker.csv` / `.json`) stays at the repo
  root for now. The CSV is an export of the JSON; the JSON wins if they
  ever disagree.
- **Future direction: data eventually lives outside the repo in a
  database, not in git.** Until then, every script reads and writes data
  through the `config.yaml` paths layer, so that move is a config
  change, not a rewrite of every script.
- Before changing the dataset, back it up to `data/snapshots/` with a
  dated, descriptive name (`congress-money-tracker-pre-<change>.csv/.json`).
  The folder is local and gitignored; git history is the record of every
  committed version.
- **Keep the tour current.** A change that adds, removes or renames a
  pipeline step, a rule, a path or code the tour quotes updates
  `onboarding/index.html` in the same change; `tests/test_onboarding.py`
  fails until it does. The worked example's figures belong to the snapshot
  the tour names: after a rebaseline that test skips with a reminder, and
  the example is refreshed in a follow-up.

## 4. Data rules

- **FEC filings are the spine and source of truth.** OpenSecrets is a
  cross-check only, never a primary source. Every number traces to a
  filing; methodology §3–§4 names the file and columns for each family.
- **A changed FEC file layout stops the build.** The readers in
  `receipts/fec/` raise `LayoutChanged` when a row has the wrong number
  of fields or a column is missing. Update the reader to the new layout;
  never skip or blank-fill rows to get past it.
- **Never blend columns.**
  - Earmark columns are subsets of the headline column — never added again.
  - UDP / outside spending is **excluded from `total_accepted`**. It is
    money spent *about* a race, never given to the campaign.
  - `total_accepted` (career) = individual contributions + corporate PAC
    + AIPAC PAC direct. New columns never change this definition; they
    are shown separately.
- **Clean rule (generalized, methodology §14).** A 120th member is
  `unverified` (`clean_2026 = null`) only if they have **no 2026 entries
  in ANY money source**. A member who ran unopposed in 2026
  (`unopposed_2026` — no other candidate in the race with receipts over
  $0 in weball26; the race comes from the filing's own row, not the
  roster district) is also null, not clean. When a member's real 2026
  campaign is not linked in the roster, linking it is a roster change,
  never something to do unilaterally. Career-clean is derived from
  career money columns only and is untouched by the unopposed rule.
- **Cutoffs differ by data family and must be labeled everywhere.**
  Committee money (pas2), weball-derived figures (individual,
  self-funding, topline) and all-IE (UDP too) each have their own
  coverage end date. `config.yaml` `verification.coverage_end` is the
  one place they are set, and they are re-judged at every rebaseline.
  The current cycle is partial — say so wherever its figures appear.
- **Weball is a lower bound where the FEC API runs ahead — document the
  gap, never paper over it.** Spot-check named cases against the FEC
  API where the bulk lags.
- **All-IE "career" means 2022–2026 only** (the 2010–2020 IE files are
  not staged) — label it as such everywhere. IE files contain large
  amounts of bogus filings, so the filter (registered committee +
  identified candidate) and the excluded amounts are part of the method
  (methodology §4, §8), not an implementation detail.
- **Freshness is an overlay, not part of the dataset.**
  `receipts/ingest/pull_freshness.py` reports late money (Form 6 48-Hour
  Notices, F24 24/48-hour IE, totals refresh) into
  `data/intermediate/freshness_snapshot.json` — labeled by source and
  date, **never merged into dataset totals**. It is a separate entry
  point, not in `rebuild.py`'s default pipeline. Production runs need a
  registered api.data.gov key (`FEC_API_KEY`); DEMO_KEY is spot-checks
  only and the driver refuses `--all` on it. `--all` runs every leg for
  every roster person.

## 5. Verification — the gate

A change to data or pipeline is not done until it passes this gate:

**When to run what — two tiers.** Per commit (tier one — seconds to a
couple of minutes): `ruff check receipts tests`, `ruff format --check
receipts tests`, `mypy`, and the tests the change touches — the test
file for each module changed, plus the fast structural guards (docs,
onboarding, code quality, config). The full suite is not a per-commit
check: it takes minutes, not seconds, and running it per commit is how
verification time balloons. Once per batch of commits, before the pull
request is opened (tier two): the full suite, `python3 -m pytest -q
--cov=receipts tests`, and the full rebuild (steps 1 and 2 below). CI
runs the whole gate again on the pull request. A batch that touches
only docs or tests never needs the rebuild. If a batch rebuild fails,
find the commit with `git bisect`; never adjust a figure to get past
it.

1. **Full rebuild from the pinned snapshot reproduces the committed
   dataset byte-identically:**

   ```sh
   ./fetch_snapshot.sh        # stages the snapshot named in baseline.json
   python3 receipts/rebuild.py
   ```

   It runs the pipeline in order (roster → FEC lookup → store →
   run checks → dbt silver → square-one corrections → UDP → self-funding →
   other committees → all-IE → pro-Israel PACs → opposition → dbt money
   models and marts → dataset (with
   2026) → primary targets → verify), backing the current dataset up
   to `data/snapshots/` first. It refuses to run on anything but the
   snapshot recorded in `data/source/baseline.json` (`_snapshot`): the
   FEC updates its bulk files in place, so a live download is a
   different input and can never reproduce a committed dataset.
   The run checks (`receipts/validate/run_history.py`) stop a rebuild when
   a FEC file lost rows since the last snapshot in
   `data/source/run_history.csv`, or the newest current-cycle file is
   stale (limits in `config.yaml` → `run_checks`). A rebaseline records
   the snapshot's rows there, so they land with the refresh PR.
2. **All audits in `receipts/validate/verify_dataset.py` pass** (per-cycle
   sums for every column family, roster totals, all rank columns, clean
   counts and the generalized clean rule, tiers, 2026 columns,
   opposition, dedup, CSV↔JSON agreement, row order). Exit non-zero on
   any mismatch. **Every data-dependent expected figure lives in
   `data/source/baseline.json`**, never as a literal in a script or in
   `config.yaml` (`receipts/common/baseline.py`; config keeps policy values
   only — thresholds, presets, committee IDs).
2a. **New FEC data is accepted only by a reviewed rebaseline:** publish
   a snapshot ("FEC snapshot" workflow), `./fetch_snapshot.sh <tag>`,
   set `data_as_of`, `python3 receipts/rebuild.py --rebaseline`, and review
   `git diff data/source/baseline.json` — every figure that moved, old
   next to new, including what the public page says (`site.*`). The
   rebaseline still enforces cross-step agreement (two steps that
   compute the same figure must match). A rebaseline changes public
   figures, so it lands by pull request with Craig's go-ahead (§6),
   never by a bot push.
3. **If any value differs, STOP and report — never adjust a figure to
   match.** A mismatch means the code, the data, or the method is
   wrong; find which one.
4. **The verifier checks the dataset against its own definitions, so it
   cannot catch a missing money dimension.** Any new money type needs a
   **coverage check** — what the FEC reports vs what the tracker
   covers — not just a math check. (This is how the self-funding blind
   spot survived: candidate loans and own contributions were never
   pulled, so no audit could notice them missing.)
5. New columns, rules, or definitions land in `methodology.md` **in the
   same change** that lands the data.

## 6. Hard no's

- **Nothing goes public without Craig's explicit go-ahead.** The live
  site (GitHub Pages, publishing source `docs/` on `master`, enabled by
  Craig) is the one public surface; nothing BEYOND it goes
  public — do not share or publish anything else derived from the repo,
  do not enable any other publishing. The intro page stays private.
  Public launch beyond the live site is his call, in his words.
- **Nothing goes out under Craig's name without his approval** — no
  emails, posts, or submissions.
- **No invented figures. No guessed URLs.** If a value isn't in a
  source you can cite, say you don't have it. If a route is blocked,
  document the blocker — do not invent a workaround or fake the data.
- **Never hand-edit generated files** — the dataset CSV/JSON and
  everything in `data/intermediate/` are rebuilt, not edited. Edit the
  scripts and docs; let the rebuild regenerate the rest. (Same rule
  applies to the web tracker page: it re-embeds the dataset; it is
  never the master.)

## 7. Reporting

Every build reports back with evidence, not adjectives:

- md5s of the dataset CSV/JSON, audit count and result, the commit
  list (one change per commit), and what changed.
- **Open items get documented** in `STATUS.md`, never silently
  dropped. If an access route is blocked, name the
  blocker and what it would take to unblock it.
- If a verification step fails, report what failed, what the evidence
  says, and what happens next — and stop. Do not retry a blocked step
  through another tool or agent.

## 8. Automation (GitHub Actions)

Four workflows in `.github/workflows/` (see `README.md`, "Automation
(GitHub Actions)", for the operator-facing version):

- **`ci.yml`** — push + pull request to `master`. Checkout, Python 3.12,
  `pip install -r requirements.txt`, `./fetch_snapshot.sh` (the pinned
  snapshot, sha256-verified), `python3 receipts/rebuild.py`, then **fail
  unless the rebuild reproduces the committed dataset byte-identically**
  (`git diff --exit-code` on `congress-money-tracker.csv` / `.json`),
  then `build_site.py`, **fail if any committed page is not the rebuilt
  page** (`docs/index.html`, `docs/explore/index.html`,
  `docs/methodology/index.html`, timestamp aside), then `verify_site.py
  --webkit` (the phone story checks run again in WebKit as an iPhone;
  CI installs Chromium and WebKit). No deploy
  step — GitHub Pages serves `docs/` on `master` automatically. The JS
  unit tests run in their own step after the type check
  (`node --test "receipts/site/tests/*.test.mjs"`, Node's built-in runner,
  no dependencies; node is preinstalled on the runner).
  `permissions: contents: read`. Needs no secrets, so it is safe on PRs
  from forks.
- **`fec-snapshot.yml`** — manual, and called by the refresh. Publishes the live FEC bulk files as
  an immutable `fec-bulk-<date>` Release (raw files + `SHA256SUMS` +
  `PROVENANCE.tsv`). Public FEC data; Craig approved publishing these
  snapshots. Does not touch the dataset.
- **`fec-archive.yml`** — on a push to `master` that changes the dataset
  or the baseline, or by hand. Rebuilds from the pinned snapshot, fails
  unless the rebuild reproduces the committed dataset, and publishes every
  store table and dbt model as Parquet (`receipts/store/archive.py`) in an
  immutable `run-<snapshot date>-<commit>` Release. Public, like the FEC
  snapshots (Craig's decision). Never touches the repo.
- **`fec-refresh.yml`** — weekly (Sundays 09:17 UTC), on demand, or on
  a push to `refresh-now`. Automates §5 step 2a: snapshot today's bulk
  and candidate files (via `fec-snapshot.yml`), stage them, set
  `data_as_of`, `python3 receipts/rebuild.py --rebaseline`, and, if any
  baseline figure moved, open a pull request from a fresh
  `fec-refresh-<date>-r<run>` branch listing every moved figure
  (`receipts/validate/baseline_changes.py`), start CI on it, and close any
  older open refresh pull request as superseded. **It never pushes to
  `master` and never force-pushes**; merging is Craig's call (§6), after
  re-judging `verification.coverage_end`, which the workflow leaves as
  it was. It replaced `scheduled-refresh.yml`, which rebuilt from a
  live download.

**Pinned, not cached.** CI stages the pinned snapshot Release on every
run and verifies every sha256, so its inputs are identified by content.
Never point CI back at `./download_bulk.sh`: a live download is a
different input every day. Only the snapshot step downloads live files.

**Freshness overlay — not scheduled.** `pull_freshness.py --all` ran only
in the retired scheduled refresh, which never completed a run. No
workflow runs it now; it is run by hand with the `FEC_API_KEY` key
(registered by Craig at api.data.gov, also a repository secret; rotate it in Settings → Secrets and variables → Actions if
it leaks or expires). `--all` also runs the config-listed F24 committee sweeps.

**Workflow files change like any other code** — one change per commit
(§2), and a workflow change is its own commit, never bundled with a data
or pipeline change.

## 9. Code style (Craig)

Code should read without commentary: small functions, names that say
what a thing is, one level of abstraction per function. Use comments
sparingly — only for a reason the code cannot show (an FEC quirk, a
decision and who made it). Do not narrate history or restate the code
in comments; history belongs in commit messages and `STATUS.md`,
definitions in `methodology.md`. Much of the existing code predates
this rule and is being refactored toward it.

Tooling enforces the mechanical part: `ruff check receipts tests` and
`ruff format --check receipts tests` must pass (CI runs both; the rules
are in `pyproject.toml`). Run `ruff format receipts tests` before
committing. A script does its work in `main()` under
`if __name__ == '__main__':`, never at import.

## 10. Human workflow (Craig in VS Code)

Craig works on this repo in VS Code on a local clone. The same rules
apply, in human form:

- Pull before starting, push when done. Work on a branch
  (`craig/<thing>`) or state the area you're touching; never work the
  same files as a running agent job.
- Never hand-edit generated files (dataset, `data/intermediate/`).
- The bulk data (several GB, gitignored) is **not in the clone** — a local
  rebuild needs the documented download (`README.md`,
  `research/bulk-inventory.md`). Editing code, methodology, or docs
  doesn't need it.
- A fuller human-facing `CONTRIBUTING.md` may follow; this file is the
  agent contract.
