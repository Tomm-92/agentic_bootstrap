"""The `conformance` stage: report.md matches the approved request."""

import re
from pathlib import Path
from typing import Any

MAX_LINES = 200


def _names(text: str, item: str) -> bool:
  """Whether the text has the item as whole words, however its lines wrap."""
  words = re.escape(' '.join(item.split()))
  return re.search(rf'(?<!\w){words}(?!\w)', ' '.join(text.split())) is not None


def check(item: Path, intent: dict[str, Any]) -> list[dict[str, Any]]:
  report = item / 'report.md'
  text = report.read_text() if report.is_file() else ''
  if not text.strip():
    return [_finding('missing', 'report.md is missing or empty.')]
  findings = []
  if len(text.splitlines()) > MAX_LINES:
    findings.append(_finding('length', f'The report is over {MAX_LINES} lines.'))
  heading = re.search(r'^ {0,3}#{1,6}[ \t]+(.*)$', text, re.MULTILINE)
  if heading is None or heading[1].strip() != intent['title'].strip():
    findings.append(
      _finding('title', f'The first heading is not the approved title, {intent["title"]!r}.')
    )
  findings += [
    _finding(field, f'The report does not name {name!r}, from the requested {field}.')
    for field in ('columns', 'questions')
    for name in intent.get(field, [])
    if not _names(text, name)
  ]
  return findings


def _finding(rule: str, message: str) -> dict[str, Any]:
  return {
    'rule': f'conformance/{rule}',
    'severity': 'critical',
    'message': message,
    'file': 'report.md',
    'line': 1,
  }
