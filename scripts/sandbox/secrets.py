"""The `secrets` stage: credentials anywhere in the work item (SEC-002)."""

import json
import subprocess
from pathlib import Path
from typing import Any


def check(item: Path, intent: dict[str, Any]) -> list[dict[str, Any]]:
  del intent  # Every stage is called the same way.
  command = ['gitleaks', 'dir', '--redact', '--no-banner', '--exit-code', '0']
  # Without this, a `gitleaks:allow` comment in the report would hide its secret.
  command += ['--ignore-gitleaks-allow', '--report-format', 'json', '--report-path', '-']
  result = subprocess.run(  # noqa: S603 - a fixed command on the work item
    [*command, str(item)], capture_output=True, text=True, check=True
  )
  return [
    {
      'rule': f'secrets/{leak["RuleID"]}',
      'severity': 'critical',
      'message': 'A secret. Remove it.',
      'file': str(Path(leak['File']).relative_to(item)),
      'line': leak['StartLine'],
    }
    for leak in json.loads(result.stdout)
  ]
