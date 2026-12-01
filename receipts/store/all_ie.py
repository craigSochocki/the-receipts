#!/usr/bin/env python3
"""The outside-spending filter report: what each IE file held and what the filter left out.

The counted spending itself is in dbt (dbt/models/money/all_ie_*.sql). This step reports on
the rows dbt never sees: the excluded amounts per bucket, near-duplicate filings, and what
blank-ID rows would attribute by name (data/intermediate/all_ie_per_cycle.json). Nothing
here changes a published figure.
"""

from receipts.common.log import log, run
from receipts.common.settings import load_roster, settings
from receipts.store.all_ie_report import blank_attribution_by_cycle, file_exclusions, write_report
from receipts.store.ie_rows import REPLACED, Expenditure, Roster
from receipts.store.read import connect

ROWS = (
    'SELECT spender_id, spender_name, candidate_id, candidate_name, cycle, direction, '
    'amount_cents, office, office_state, office_district, expenditure_date, transaction_id, '
    'excluded_because FROM outside_spending ORDER BY cycle, file_order NULLS LAST'
)


def read_store():
    with connect() as db:
        rows = [Expenditure(*row) for row in db.execute(ROWS).fetchall()]
        columns = dict(
            db.execute("SELECT cycle, columns FROM files_read WHERE file = 'ie'").fetchall()
        )
    return rows, {cycle: (text or '').split(',') for cycle, text in columns.items()}


def main():
    rows, columns = read_store()
    roster = Roster(load_roster())
    kept = [x for x in rows if x.excluded_because != REPLACED]
    included = [x for x in kept if x.counted]
    exclusions = {
        cycle: file_exclusions([x for x in rows if x.cycle == cycle], columns[cycle])
        for cycle in settings().cycles.ie
    }
    blank_diagnostic, collisions = blank_attribution_by_cycle(included, kept, roster)
    write_report(kept, exclusions, blank_diagnostic, collisions)
    for cycle in settings().cycles.ie:
        log.info(f'{cycle} included: {exclusions[cycle]["included"]}')


if __name__ == '__main__':
    run(main)
