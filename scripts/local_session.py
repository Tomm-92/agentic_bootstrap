"""Runs one session through the governed app, against the durable session log (EVID-001)."""

import argparse
import asyncio
import json
import sys
from collections.abc import AsyncGenerator
from typing import override

from google.adk.flows.llm_flows.functions import REQUEST_CONFIRMATION_FUNCTION_CALL_NAME
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions.database_session_service import DatabaseSessionService
from google.adk.telemetry.setup import maybe_set_otel_providers
from google.genai import types
from opentelemetry import metrics, trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from app import agent

SESSIONS = agent.REPO / '.sessions'
USAGE = types.GenerateContentResponseUsageMetadata(
  prompt_token_count=10, candidates_token_count=5, total_token_count=15
)


class ScriptedLlm(BaseLlm):
  """Proposes a report on sample.csv and asks for its approval, spending nothing."""

  model: str = 'scripted-fake'

  @override
  async def generate_content_async(
    self, llm_request: LlmRequest, stream: bool = False
  ) -> AsyncGenerator[LlmResponse]:
    responses = [
      p.function_response.response or {}
      for c in llm_request.contents
      for p in c.parts or []
      if p.function_response
    ]
    step = types.FunctionCall(
      name='propose_intent',
      args={'request': {'csv_file': 'sample.csv', 'title': 'Sample report'}},
    )
    if responses:
      args = {'request': responses[-1]['request'], 'work_item': 'sample-report'}
      step = types.FunctionCall(name='approve_intent', args=args)
    content = types.Content(role='model', parts=[types.Part(function_call=step)])
    yield LlmResponse(content=content, usage_metadata=USAGE)


async def run(prompt: str) -> None:
  SESSIONS.mkdir(exist_ok=True)
  service = DatabaseSessionService(f'sqlite+aiosqlite:///{SESSIONS / "sessions.db"}')
  runner = Runner(app=agent.app, session_service=service)
  session = await service.create_session(app_name=runner.app_name, user_id='local')
  message = types.Content(role='user', parts=[types.Part(text=prompt)])
  sys.stdout.write(f'session {session.id}\n')
  async for event in runner.run_async(user_id='local', session_id=session.id, new_message=message):
    for part in (event.content.parts or []) if event.content else []:
      if part.text:
        sys.stdout.write(f'{part.text}\n')
      call = part.function_call
      if call and call.name == REQUEST_CONFIRMATION_FUNCTION_CALL_NAME:
        waiting = (call.args or {})['originalFunctionCall']
        sys.stdout.write(f'waiting for confirmation: {json.dumps(waiting, indent=2)}\n')
  await runner.close()
  # The batch exporters would otherwise lose whatever hasn't been sent when this exits.
  for provider in (trace.get_tracer_provider(), metrics.get_meter_provider()):
    if isinstance(provider, TracerProvider | MeterProvider):
      provider.force_flush()


if __name__ == '__main__':
  parser = argparse.ArgumentParser(description=__doc__)
  # Fake by default, so a forgotten flag spends nothing and only --real needs approval.
  parser.add_argument('--real', action='store_true', help='call the paid model (COST-001)')
  parser.add_argument('prompt')
  args = parser.parse_args()
  if not args.real:
    agent.root_agent.model = agent.reviewer_agent.model = ScriptedLlm()
  maybe_set_otel_providers(otel_resource=Resource.create({'service.name': agent.app.name}))
  asyncio.run(run(args.prompt))
