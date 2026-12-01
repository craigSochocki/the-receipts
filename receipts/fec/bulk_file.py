"""Rows of a pipe-delimited FEC bulk file, as named records, and its amounts in exact cents."""

from collections.abc import Iterator
from pathlib import Path
from typing import Generic, NamedTuple, TypeVar

from receipts.domain.money import Money

Record = TypeVar('Record', bound=NamedTuple)


class LayoutChanged(Exception):
    """An FEC file no longer has the columns its reader expects."""


def parse_cents(text: str) -> int:
    """Exact integer cents for an amount as the FEC files write it; blank or '-' reads as zero.

    Dollar signs and thousands separators are tolerated; unlike Money.parse,
    a third decimal place is an error, never rounded away.
    """
    raw = text.replace('$', '').replace(',', '').strip()
    if raw in ('', '-'):
        return 0
    negative = raw.startswith('-')
    if negative:
        raw = raw[1:]
    dollars, _, cents = raw.partition('.')
    if len(cents) > 2:
        raise ValueError(f'amount {text!r} has more than two decimals')
    dollars = dollars or '0'
    cents = (cents + '00')[:2]
    if not dollars.isdigit() or not cents.isdigit():
        raise ValueError(f'amount {text!r} is not a number')
    total = int(dollars) * 100 + int(cents)
    return -total if negative else total


def fec_money(text: str) -> Money:
    return Money(parse_cents(text))


class BulkFile(Generic[Record]):
    def __init__(self, path: Path, record: type[Record]) -> None:
        self.path = path
        self.record = record
        self.rows_read = 0

    def __iter__(self) -> Iterator[Record]:
        width = len(self.record._fields)
        with open(self.path, encoding='utf-8', errors='replace') as lines:
            for self.rows_read, line in enumerate(lines, start=1):
                fields = line.rstrip('\n').split('|')
                if len(fields) != width:
                    raise LayoutChanged(
                        f'{self.path} line {self.rows_read} has {len(fields)} fields where '
                        f'{self.record.__name__} expects {width}: the FEC file layout changed'
                    )
                yield self.record._make(fields)
