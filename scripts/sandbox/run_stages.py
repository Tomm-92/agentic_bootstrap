"""The sandbox's entrypoint: runs the named stages, then writes their SARIF and the gate."""

import json
import re
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from scripts.sandbox import conformance, content, secrets

STAGES = {'secrets': secrets.check, 'conformance': conformance.check, 'content': content.check}


def read_severity_gate(thresholds: str) -> dict[str, str]:
  """Reads one mapping from thresholds.yaml, because the image has no YAML library."""
  [block] = re.findall(r'^severity_gate:.*\n((?: +.*\n?)+)', thresholds, re.MULTILINE)
  return dict(re.findall(r'^ +(\w+): *(\w+)', block, re.MULTILINE))


def gate(severities: Iterable[str], severity_gate: dict[str, str]) -> str:
  outcomes = {severity_gate[severity] for severity in severities}
  return next((o for o in ('block', 'acknowledge') if o in outcomes), 'pass')


def _sarif_run(stage: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
  return {
    'tool': {'driver': {'name': stage}},
    'results': [
      {
        'ruleId': f['rule'],
        'level': 'error',
        'message': {'text': f['message']},
        'locations': [
          {
            'physicalLocation': {
              'artifactLocation': {'uri': f['file']},
              'region': {'startLine': f['line']},
            }
          }
        ],
        'properties': {'severity': f['severity']},
      }
      for f in findings
    ],
  }


def main(stages: list[str], work: Path) -> None:
  severity_gate = read_severity_gate((work / 'thresholds.yaml').read_text())
  intent = json.loads((work / 'intent.json').read_text())
  found = {stage: STAGES[stage](work / 'item', intent) for stage in stages}
  counts = Counter(f['severity'] for findings in found.values() for f in findings)
  sarif = {
    '$schema': 'https://json.schemastore.org/sarif-2.1.0.json',
    'version': '2.1.0',
    'runs': [_sarif_run(stage, findings) for stage, findings in found.items()],
  }
  summary = {
    'gate': gate(counts, severity_gate),
    'counts_by_severity': {severity: counts[severity] for severity in severity_gate},
    'stages': found,
  }
  results = work / 'results'
  (results / 'verify.sarif').write_text(json.dumps(sarif, indent=2))
  (results / 'verify_summary.json').write_text(json.dumps(summary, indent=2))


if __name__ == '__main__':
  main(sys.argv[1:], Path('/work'))
