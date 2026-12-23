"""The conventions in app/AGENTS.md that can be checked without a model."""

import inspect
from pathlib import Path

import pytest
import yaml
from google.adk.cli.utils.agent_loader import AgentLoader
from google.adk.models.anthropic_llm import AnthropicLlm
from google.adk.tools.tool_context import ToolContext

from app import agent

PROJECT = Path(__file__).parent.parent.parent


def _all_agents(root=agent.root_agent):
  yield root
  for sub_agent in root.sub_agents:
    yield from _all_agents(sub_agent)


def test_agent_folders_are_laid_out_for_adk_web():
  # ADK lists every top-level folder with an agent.py, a root_agent.yaml or
  # an __init__.py, so tests/ must not be a package.
  names = AgentLoader(str(PROJECT)).list_agents()
  assert names == ['app']
  for name in names:
    assert name.isidentifier(), name
    assert 'from . import agent' in (PROJECT / name / '__init__.py').read_text()


def _check_models():
  allowed = yaml.safe_load((PROJECT / 'governance/allowlists/models.yaml').read_text())['models']
  # Non-LLM agents have no model field.
  models = {a.name: a.model for a in _all_agents() if getattr(a, 'model', None)}
  assert set(models) == {'root_agent', 'reviewer_agent'}
  assert models['reviewer_agent'].model in {m['id'] for m in allowed if 'reviewer' in m['use']}


def test_only_the_root_and_reviewer_set_a_model():
  _check_models()


@pytest.mark.parametrize(
  ('name', 'model'),
  [('analyst_agent', agent.REVIEWER_MODEL_ID), ('reviewer_agent', agent.MODEL_ID)],
)
def test_another_model_or_an_unlisted_reviewer_fails(monkeypatch, name, model):
  monkeypatch.setattr(agent.root_agent.find_agent(name), 'model', AnthropicLlm(model=model))
  with pytest.raises(AssertionError):
    _check_models()


def test_the_reviewer_runs_on_a_different_model_from_the_executor():
  # REV-001. The executor inherits the root's model.
  executor, reviewer = agent.analyst_agent.canonical_model, agent.reviewer_agent.canonical_model
  assert executor.model == agent.MODEL_ID
  assert reviewer.model != executor.model


def test_every_agent_has_a_description():
  assert all(a.description for a in _all_agents())


def test_sub_agents_hold_the_trust_boundary():
  # SPEC-001: a sub-agent is called with only its validated input, and never takes over.
  for sub_agent in list(_all_agents())[1:]:
    assert sub_agent.mode == 'single_turn', sub_agent.name
    assert sub_agent.input_schema is not None, sub_agent.name
    assert sub_agent.include_contents == 'none', sub_agent.name
    assert sub_agent.disallow_transfer_to_parent, sub_agent.name
    assert sub_agent.disallow_transfer_to_peers, sub_agent.name


def test_tool_schemas_are_complete():
  # A governed tool wraps its function.
  tools = {getattr(t, 'func', t) for a in _all_agents() for t in a.tools}
  tools = {t for t in tools if inspect.isfunction(t)}
  for tool in tools:
    # eval_str resolves string annotations from `from __future__ import annotations`.
    sig = inspect.signature(tool, eval_str=True)
    params = [p for p in sig.parameters.values() if p.annotation is not ToolContext]
    doc = tool.__doc__ or ''
    assert sig.return_annotation is not inspect.Signature.empty, tool.__name__
    assert all(p.annotation is not inspect.Parameter.empty for p in params), tool.__name__
    assert 'Returns:' in doc, tool.__name__
    assert all(f'{p.name}:' in doc for p in params), tool.__name__
