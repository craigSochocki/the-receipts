"""The FEC snapshot staged under data/raw, for tests that read its files.

Expected row counts come from data/source/run_history.csv, which a
rebaseline records for each snapshot, so a refresh never needs a test
edited to match new FEC data.
"""

from receipts.common.settings import settings
from receipts.validate.run_history import recorded


def tag() -> str:
    return (settings().paths.bulk / 'SNAPSHOT').read_text().strip()


def rows_read(file: str, cycle: int) -> int:
    """Rows the rebuild read from one file of the staged snapshot."""
    staged = tag()
    [row] = [
        r for r in recorded() if (r['snapshot'], r['file'], r['cycle']) == (staged, file, cycle)
    ]
    return row['rows_read']
