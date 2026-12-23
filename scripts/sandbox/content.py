"""The `content` stage: every number is grounded, and there is no personal data.

No finding repeats what it matched, because findings reach the model and the run record.
"""

import json
import re
from collections.abc import Iterator
from decimal import ROUND_HALF_UP, Context, Decimal
from pathlib import Path
from typing import Any

# A digit straight after a letter or digit is inside a word, such as Q1. An underscore isn't
# part of the word, because Markdown's _12_ is emphasis.
NUMBER = re.compile(
  r'(?<![^\W_])[-\u2212]?'
  r'(?:(?:\d{1,3}(?:,\d{3})+(?!\d)|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d{1,3})?'
)
# List markers and heading numbers. A heading number needs a dot or bracket, so that
# "## 500 rows" is checked.
MARKER = re.compile(
  r'^\s*(?:(?:[-*+]|\d{1,3}[.)])\s+|#+\s+\d{1,3}(?:(?:\.\d{1,3})*[.)]|(?:\.\d{1,3})+)\s+)'
)
EMAIL = re.compile(r'[\w.+-]{1,64}@[\w-]+\.\w')
# 10 to 19 digits, in groups or not.
DIGITS = re.compile(r'(?<!\d)(?<!\d[ .-])\+?\d(?:[ .-]?\d){9,18}(?![ .-]?\d)')
MAX_PHONE = 15
MIN_CARD = 13
# Wide enough for any float. Without traps, a number with more digits compares unequal.
WIDE = Context(prec=400, rounding=ROUND_HALF_UP, traps=[])


def _numbers(text: str) -> Iterator[Decimal]:
  for match in NUMBER.finditer(text):
    yield Decimal(match[0].replace(',', '').replace('\u2212', '-'))


def _leaves(node: object) -> Iterator[str]:
  if isinstance(node, dict):
    node = list(node.values())
  if isinstance(node, list):
    for child in node:
      yield from _leaves(child)
  else:
    yield str(node)


def _grounded(number: Decimal, sources: set[Decimal]) -> bool:
  decimals = min(int(number.as_tuple().exponent), 0)
  unit = Decimal((0, (1,), decimals))
  return any(source.quantize(unit, context=WIDE) == number for source in sources)


def _luhn(digits: str) -> bool:
  doubled = [int(d) * (1 + i % 2) for i, d in enumerate(reversed(digits))]
  return sum(d // 10 + d % 10 for d in doubled) % 10 == 0


def _personal(line: str) -> Iterator[str]:
  if EMAIL.search(line):
    yield 'email address'
  for match in DIGITS.finditer(line):
    # A plain decimal, such as a mean, isn't in groups. Grounding covers it.
    if re.fullmatch(r'\d+\.\d+', match[0]):
      continue
    digits = re.sub(r'\D', '', match[0])
    if len(digits) >= MIN_CARD and _luhn(digits):
      yield 'card number'
    elif len(digits) <= MAX_PHONE and digits != match[0]:
      yield 'phone number'


def check(item: Path, intent: dict[str, Any]) -> list[dict[str, Any]]:
  report = item / 'report.md'
  if not report.is_file():
    return []  # The conformance stage blocks on this.
  sources = {
    number
    for leaf in _leaves([json.loads((item / 'stats.json').read_text()), intent])
    for number in _numbers(leaf)
  }
  findings = []
  for line_number, line in enumerate(report.read_text().splitlines(), 1):
    place = {'file': 'report.md', 'line': line_number}
    findings += [
      {
        'rule': 'content/ungrounded-number',
        'severity': 'critical',
        'message': f'Number {n} on the line is not in stats.json or the approved request.',
        **place,
      }
      for n, number in enumerate(_numbers(MARKER.sub('', line)), 1)
      if not _grounded(number, sources)
    ]
    findings += [
      {
        'rule': 'content/personal-data',
        'severity': 'high',
        'message': f'The line has what looks like personal data: {kind}.',
        **place,
      }
      for kind in _personal(line)
    ]
  return findings
