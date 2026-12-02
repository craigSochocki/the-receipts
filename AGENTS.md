# AGENTS.md — The Receipts

The rules for every agent and person working in this repo. Read it first.
It is the contract; the detail lives where it is used:

- `README.md` — setup, rebuild, snapshots, the site, automation, layout, and
  pushing from the agent VM.
- `methodology.md` — every column, source, rule and limitation. It wins any
  disagreement about a definition.
- `architecture.md` — the design: data model, North Star, gaps.
- `STATUS.md` — where the build stands, open items, history.
- `onboarding/index.html` — the codebase tour.

**Docs describe; data records.** This file, `README.md`, `architecture.md`,
`methodology.md`, `config.yaml` comments and code comments carry no result
figures, named cases or dated history. Results live in
`data/source/baseline.json` and the dataset, evidence in `research/`, history
and open items in `STATUS.md` (`tests/test_docs_have_no_figures.py`).

## 1. The job

Expose the effect money has on politics as a **voter guide for 2028**. This
tracker is layer 1: every person in the 119th Congress or named to the 120th,
one row per person, and the money behind them from FEC filings.
**Show the evidence, never just the number:** every figure traces to an FEC
filing, and a number without its definition in `methodology.md` is not done.

## 2. Git

- `master` on `github.com/craigSochocki/the-receipts` is the shared source of
  truth. Pull before starting; push when done. Work on a branch
  (`craig/<thing>`, `claude/<thing>`) and never work the same files as another
  agent or person at the same time.
- **One change per commit**, named for what it does (`feat(store): …`,
  `fix(dedup): …`, `docs(methodology): …`, `data: …`). A workflow change is its
  own commit.

## 3. Code

- `config.yaml` is the one place for shared values; scripts resolve paths
  through `settings()` (`receipts/common/settings.py`), never from absolute
  paths, the working directory, or at import time.
- Money rules live in dbt (`dbt/models/money/`); Python loads raw files,
  resolves names and runs the classifiers. Data moves through the
  `config.yaml` paths layer, so moving it to a database is a config change.
- Code reads without commentary: small functions, names that say what a thing
  is. Comments only for what the code cannot show (an FEC quirk, a decision and
  who made it). `ruff check`, `ruff format --check` and `mypy` pass. A script
  works in `main()` under `if __name__ == '__main__':`.
- A change to a pipeline step, rule, path or quoted code updates
  `onboarding/index.html` in the same change (`tests/test_onboarding.py`).

## 4. Data

- **FEC filings are the source of truth.** OpenSecrets is a cross-check only.
- **A changed FEC file layout stops the build** (`LayoutChanged`): update the
  reader, never skip or blank-fill rows.
- **Never blend columns.** Earmarks are subsets of their headline column. UDP
  and other outside spending are never in `total_accepted`, which is individual
  + corporate PAC + AIPAC PAC direct. New columns sit beside it, never in it.
- **Cutoffs differ by data family** and are labelled wherever figures appear;
  `config.yaml` `verification.coverage_end` sets them, re-judged at every
  rebaseline. The current cycle is partial: say so.
- **Freshness is an overlay**, never merged into dataset totals.
- **Never hand-edit generated files:** the dataset, `data/intermediate/` and
  `docs/` are rebuilt. Back the dataset up to `data/snapshots/` before
  changing it.
- The clean rule, the unopposed rule, the IE filter and every other
  definition are in `methodology.md`; change them there, with the data.

## 5. Verification — the gate

1. **Per commit:** ruff, ruff format, mypy, the tests for what changed and the
   structural guards (docs, onboarding, code quality, config). **Per batch,
   before the pull request:** the full suite and the full rebuild; a batch of
   docs or tests only needs no rebuild. A failed batch rebuild is traced to its
   commit with `git bisect`.
2. **The rebuild reproduces the committed dataset byte for byte** from the
   pinned snapshot (`./fetch_snapshot.sh`, `python3 receipts/rebuild.py`), and
   every audit in `receipts/validate/verify_dataset.py` passes. Every
   data-dependent expected figure lives in `data/source/baseline.json`.
2a. **New FEC data comes in only by a reviewed rebaseline** (README, "Pinned
   snapshots and the baseline"): it changes public figures, so it lands by pull
   request with Craig's go-ahead.
3. **If a value differs, stop and report.** Never adjust a figure, a pin or a
   test to match; find whether the code, the data or the method is wrong.
4. **A new kind of money needs a coverage check** — what the FEC reports
   against what the tracker covers — not just a math check.
5. New columns, rules and definitions land in `methodology.md` in the same
   change as the data.

## 6. Hard no's

- **Nothing goes public without Craig's explicit go-ahead.** The live site
  (`docs/` on `master`, GitHub Pages) is the one public surface; a change that
  alters it, or the published dataset, waits for him. Publishing anything else
  derived from the repo is his call, in his words.
- **Nothing goes out under Craig's name** — no emails, posts or submissions —
  without his approval.
- **No invented figures, no guessed URLs.** If a value is not in a source you
  can cite, say so. If a route is blocked, document the blocker.

## 7. Reporting

Report with evidence: the dataset md5s, the audit result, the commits and what
changed. Open items and blockers go in `STATUS.md`, never silently dropped.
When a check fails, say what failed, what the evidence shows and what happens
next — and stop; do not retry a blocked step through another tool or agent.
