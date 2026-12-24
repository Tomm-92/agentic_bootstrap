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
applied = pytest.mark.skipif(
  not (SKILL / 'review.md').exists(),
  reason='needs proposals/202612240818TW applied; remove this marker with the apply',
)


def section(name):
  return re.split(r'^##+ ', REQUIREMENTS.read_text().split(f'### {name} ')[1], flags=re.MULTILINE)[
    0
  ]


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
  cited = set(CITATION.findall(''.join(p.read_text() for p in SKILL.glob('*.md'))))
  assert cited - sections() == set()


def test_the_reviewer_can_only_read():
  front = yaml.safe_load((PROJECT / '.claude/agents/reviewer.md').read_text().split('---\n')[1])
  assert front['tools'] == 'Read, Grep, Glob'
  assert front['maxTurns'] == 20


@applied
@pytest.mark.parametrize(
  ('name', 'requirement', 'test'),
  [
    ('A02.4', 'The sandbox has a time limit', 'a sandbox that hangs returns an error'),
    ('A03.3', 'Every executor model call', "a resumed executor's request has the approved intent"),
    ('A03.4', 'only the findings it listed', "an old approval doesn't accept newer findings"),
    ('A03.5', 'an empty review is an error', "isn't recorded with the first one's verdict"),
  ],
)
def test_a_requirement_the_first_build_missed_is_there_with_its_test(name, requirement, test):
  body, tests = re.split(r'^Tests?\b', section(name), maxsplit=1, flags=re.MULTILINE)
  assert requirement in ' '.join(body.split())
  assert test in ' '.join(tests.split())


@applied
def test_the_final_proposal_is_tested_as_applied():
  assert '`REGISTRY` entry' in section('A05.4')
  assert 'scripts/check_proposal.sh' in section('A05.4')
  assert 'scripts/check_proposal.sh' in (SKILL / 'SKILL.md').read_text().split('| `A05` |')[1]


@applied
def test_the_builder_names_the_evals_secret():
  after_the_run = (SKILL / 'SKILL.md').read_text().split('## After the run')[1]
  for text in (section('A04.3'), after_the_run):
    assert re.findall(r'\w*ANTHROPIC_API_KEY', text) == ['EVALS_ANTHROPIC_API_KEY']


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
    pytest.param('.claude/skills/agent-builder/review.md', 60, marks=applied),
    ('docs/bootstrap-implementation/agent_governance.md', 380),
  ],
)
def test_the_files_stay_small(path, limit):
  assert len((ROOT / path).read_text().splitlines()) <= limit
