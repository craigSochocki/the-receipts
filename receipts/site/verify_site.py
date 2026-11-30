#!/usr/bin/env python3
"""Verify the three built pages against the dataset and the baseline."""

import hashlib
import sys

from receipts.common.log import run
from receipts.common.settings import settings
from receipts.site.checks.counts import composition, outcomes
from receipts.site.checks.data import coverage_stamp, data_round_trip, opposition_detail
from receipts.site.checks.figures import no_typed_figures
from receipts.site.checks.page import Site
from receipts.site.checks.runtime import (
    address_bar_resize,
    deterministic,
    javascript_parses,
    mobile_story_layout,
    mobile_story_layout_webkit,
    runtime_smoke_test,
    served_page,
    story_scrub,
    story_scrub_webkit,
)
from receipts.site.checks.static import static_story_and_table
from receipts.validate.audit import Audit

SECTIONS = [
    coverage_stamp,
    data_round_trip,
    opposition_detail,
    composition,
    outcomes,
    no_typed_figures,
    static_story_and_table,
    javascript_parses,
    served_page,
    runtime_smoke_test,
    mobile_story_layout,
    story_scrub,
    deterministic,
]

# Safari's engine, run only when asked: CI installs WebKit and passes
# --webkit; a rebaseline's verify, local or the weekly refresh, skips them.
WEBKIT_SECTIONS = [
    mobile_story_layout_webkit,
    story_scrub_webkit,
    address_bar_resize,
]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    site_dir = settings().paths.site
    paths = [
        site_dir / 'index.html',
        site_dir / 'explore' / 'index.html',
        site_dir / 'methodology' / 'index.html',
    ]
    for path in paths:
        if not path.exists():
            raise SystemExit(f'FAIL {path} does not exist: run build_site.py')
    audit = Audit()
    site = Site(site_dir)
    for page in site.pages():
        audit.check(f'no unreplaced placeholders ({page.kind})', '%%' not in page.html)
    skipped = {served_page} if '--skip-serve' in argv else set()
    sections = SECTIONS + (WEBKIT_SECTIONS if '--webkit' in argv else [])
    for section in sections:
        if section not in skipped:
            section(audit, site)
    audit.finish(
        'All site checks passed.\n'
        f'dataset md5: {hashlib.md5(settings().paths.dataset_json.read_bytes()).hexdigest()}'
    )


if __name__ == '__main__':
    run(main)
