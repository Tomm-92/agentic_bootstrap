"""Spec 202612230851TW: the agent-builder skill cites every requirement section of
agent_governance.md and no other, and stays small enough to load cheaply."""

import os
import re
from pathlib import Path

import pytest
import yaml

PROJECT = Path(__file__).parent.parent.parent
ROOT = Path(os.environ.get('AGENT_BUILDER_ROOT', PROJECT))
ROOT = ROOT if ROOT.is_absolute() else PROJECT / ROOT
SKILL = ROOT / '.claude/skills/agent-builder'
REQUIREMENTS = ROOT / 'docs/bootstrap-implementation/agent_governance.md'
CITATION = re.compile(r'\bA0[1-5]\.\d+\b')


def sections():
  return set(re.findall(r'^### (A0[1-5]\.\d+) ', REQUIREMENTS.read_text(), re.MULTILINE))


def test_every_planned_control_group_has_a_section():
  groups = set(re.findall(r'\bA0[1-5]\b', (PROJECT / 'governance/rules.yaml').read_text()))
  text = REQUIREMENTS.read_text()
  assert groups
  assert [g for g in sorted(groups) if f'\n## {g}: ' not in text] == []


def test_every_section_is_cited_by_the_skill():
  assert sections() - set(CITATION.findall((SKILL / 'SKILL.md').read_text())) == set()


def test_every_citation_names_a_section():
  cited = set(CITATION.findall((SKILL / 'SKILL.md').read_text() + (SKILL / 'step.md').read_text()))
  assert cited - sections() == set()


def test_the_reviewer_can_only_read():
  front = yaml.safe_load((PROJECT / '.claude/agents/reviewer.md').read_text().split('---\n')[1])
  assert front['tools'] == 'Read, Grep, Glob'
  assert front['maxTurns'] == 20


def test_the_readme_names_the_evals_secret():
  step = (PROJECT / 'README.md').read_text().split('**Decide on eval spending.**')[1]
  assert '`EVALS_ANTHROPIC_API_KEY`' in step.split('4. ')[0]


def test_only_the_owner_starts_the_skill():
  front = yaml.safe_load((SKILL / 'SKILL.md').read_text().split('---\n')[1])
  assert front['disable-model-invocation'] is True


@pytest.mark.parametrize(
  ('path', 'limit'),
  [
    ('.claude/skills/agent-builder/SKILL.md', 300),
    ('.claude/skills/agent-builder/step.md', 60),
    ('docs/bootstrap-implementation/agent_governance.md', 350),
  ],
)
def test_the_files_stay_small(path, limit):
  assert len((ROOT / path).read_text().splitlines()) <= limit
