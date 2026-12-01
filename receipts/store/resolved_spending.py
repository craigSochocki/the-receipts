#!/usr/bin/env python3
"""Outside spending by UDP and the listed pro-Israel PACs, with blank candidate IDs resolved.

Resolving a blank ID matches names (receipts.domain.blank_candidates),
which stays in Python; the money models in dbt/models/money/ sum and
describe these rows.
"""

import csv

from receipts.common.baseline import expected
from receipts.common.log import log, run
from receipts.common.settings import load_roster, settings
from receipts.store.gold import write_gold
from receipts.store.udp_rows import UdpRows


def listed_committees():
    """The pro-Israel PACs on the published list (data/source/pro_israel_pacs.csv)."""
    with open(settings().paths.pro_israel_pacs, newline='') as f:
        return sorted({row['committee_id'] for row in csv.DictReader(f)})


def spenders():
    """UDP first, then each listed pro-Israel committee once."""
    udp = settings().committees.udp
    return [udp, *[c for c in listed_committees() if c != udp]]


def spending_rows(spender_id, resolved):
    return [
        {
            'spender_id': spender_id,
            'row_order': n,
            'candidate_id': row.candidate_id,
            'candidate_name': row.candidate_name,
            'cycle': row.cycle,
            'direction': row.direction,
            'cents': row.cents,
            'office': row.office,
            'office_state': row.state,
            'office_district': row.district,
            'election_type': row.election_type,
            'transaction_id': row.transaction_id,
            'resolved_via': row.resolved_via,
        }
        for n, row in enumerate(resolved.rows)
    ]


def check_udp_cycle_totals(udp):
    """UDP's support + oppose total per cycle must match the baseline."""
    for cycle in settings().cycles.ie:
        total = udp.cycle_total(cycle) / 100
        if abs(total - expected(f'udp_prior_cycle_totals.{cycle}', total)) >= 0.005:
            raise SystemExit(f'UDP S+O total for {cycle} does not reconcile with the prior pull')


def main():
    roster = load_roster()
    rows = []
    for spender_id in spenders():
        resolved = UdpRows.from_store(roster, spender_id)
        if spender_id == settings().committees.udp:
            check_udp_cycle_totals(resolved)
            log.info(
                f'UDP blank candidate IDs left unresolved: {len(resolved.unresolved)}; '
                f'name-index collisions: {len(resolved.collisions)}'
            )
        rows += spending_rows(spender_id, resolved)
    write_gold('resolved_spending', rows, set())


if __name__ == '__main__':
    run(main)
