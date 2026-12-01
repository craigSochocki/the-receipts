"""Build one dbt layer (silver or marts) and run its tests."""

import json
import os
import sys

from dbt.adapters.duckdb.connections import DuckDBConnectionManager
from dbt.cli.main import dbtRunner

from receipts.common.log import run
from receipts.common.settings import settings
from receipts.domain.committee_classes import OTHER_COMMITTEE_CLASSES
from receipts.domain.weball_double_counts import FINANCIAL_FIELDS
from receipts.fec.weball import CandidateSummary
from receipts.square_one.corrected import API_CYCLES
from receipts.store.other_committees import LAMB_CANDIDATE, LAMB_CYCLE
from receipts.store.resolved_spending import listed_committees

LAYERS = {
    'silver': [
        '--select',
        'source:store',
        'path:models/silver',
        '--exclude',
        'source:gold',
        'path:models/money+',
    ],
    'marts': ['--select', 'source:gold', 'path:models/money', 'path:models/marts'],
}


def money_vars():
    """What the money models need from config, and the API correction's span."""
    cycles = settings().cycles
    return json.dumps(
        {
            'career_cycles': list(cycles.career),
            'api_cycles': list(API_CYCLES),
            'current_cycle': cycles.current,
            'ie_cycles': list(cycles.ie),
            'udp_id': settings().committees.udp,
            'pro_israel_committees': listed_committees(),
            'other_committee_classes': [c.value for c in OTHER_COMMITTEE_CLASSES],
            'reconciliation_case': {'candidate_id': LAMB_CANDIDATE, 'cycle': LAMB_CYCLE},
            'coverage_end': {
                'committee_money_pas2': str(
                    settings().verification.coverage_end.committee_money_pas2
                ),
                'weball': str(settings().verification.coverage_end.weball),
            },
            'weball_columns': {
                field: CandidateSummary._fields.index(field) + 1 for field in FINANCIAL_FIELDS
            },
        }
    )


def build(layer):
    os.environ['RECEIPTS_STORE'] = str(settings().paths.store)
    project = str(settings().root / 'dbt')
    args = [
        '--warn-error',
        'build',
        '--project-dir',
        project,
        '--profiles-dir',
        project,
        '--vars',
        money_vars(),
    ]
    try:
        result = dbtRunner().invoke([*args, *LAYERS[layer]])
    finally:
        # dbt-duckdb keeps its read-write connection open after the run; the next
        # step opens the store read-only, which DuckDB refuses in the same process.
        DuckDBConnectionManager.close_all_connections()
    if not result.success:
        raise SystemExit(f'dbt build of {layer} failed: a model or a test did not pass (see above)')


if __name__ == '__main__':
    run(build, sys.argv[1])
