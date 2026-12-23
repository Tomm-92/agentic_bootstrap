"""Real-model tests. These spend credits: run with `.venv/bin/pytest -m integration`."""

import json

import pytest
from google.adk.flows.llm_flows.functions import REQUEST_CONFIRMATION_FUNCTION_CALL_NAME
from google.adk.runners import InMemoryRunner
from google.genai import types

from app import agent


@pytest.mark.integration
@pytest.mark.asyncio
async def test_a_report_on_the_sample_passes_the_gate(tmp_path, monkeypatch):
  """Also needs Docker, for scripts/verify.sh."""
  monkeypatch.setattr(agent, 'INPUT', agent.REPO / 'tests/fixtures/markdown-report')
  monkeypatch.setattr(agent.plugin, 'output_root', tmp_path / 'output')
  runner = InMemoryRunner(app=agent.app)
  session = await runner.session_service.create_session(app_name=runner.app_name, user_id='u')
  parts = [types.Part(text='Report on sample.csv, with the title "Sample report".')]
  events = []
  # Enough turns to approve the request, every write the fix loop allows, and a few replies.
  for _ in range(agent.MAX_VERIFY_RUNS + 5):
    message = types.Content(role='user', parts=parts)
    events = [
      e async for e in runner.run_async(user_id='u', session_id=session.id, new_message=message)
    ]
    if list(tmp_path.glob('output/*/RUN_RECORD.md')):
      break
    parts = [
      types.Part(
        function_response=types.FunctionResponse(id=c.id, name=c.name, response={'confirmed': True})
      )
      for e in events
      for c in e.get_function_calls()
      if c.name == REQUEST_CONFIRMATION_FUNCTION_CALL_NAME
    ] or [types.Part(text='Yes, go ahead.')]
  # The reviewer's callback writes the record, so the report was verified and reviewed.
  records = list(tmp_path.glob('output/*/RUN_RECORD.md'))
  assert len(records) == 1, events
  summary = json.loads((records[0].parent / 'verify/verify_summary.json').read_text())
  assert summary['gate'] == 'pass'
