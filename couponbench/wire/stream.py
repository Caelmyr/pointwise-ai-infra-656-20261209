"""Read bounded physical lines from the session input stream."""
from dataclasses import dataclass

from .contracts import MAX_LINE_BYTES


@dataclass(frozen=True, slots=True)
class PhysicalLine:
    number: int
    raw: bytes
    too_long: bool


def bounded_lines(source, limit=MAX_LINE_BYTES):
    if type(limit) is not int or limit < 1:
        raise ValueError('line size limit must be positive')
    number = 0
    while chunk := source.readline(limit + 1):
        number += 1
        if len(chunk) <= limit:
            yield PhysicalLine(number, chunk, False)
            continue
        while chunk and not chunk.endswith(b'\n'):
            chunk = source.readline(limit + 1)
        yield PhysicalLine(number, b'', True)
