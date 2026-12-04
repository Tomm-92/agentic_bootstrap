"""Runs one session through the governed app, against the durable session log (EVID-001)."""

import argparse
import asyncio
import json
import sys
from collections.abc import AsyncGenerator
from typing import override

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
  """Rolls a 6-sided die and checks it for primes through the sub-agents, spending nothing."""

  model: str = 'scripted-fake'

  @override
  async def generate_content_async(
    self, llm_request: LlmRequest, stream: bool = False
  ) -> AsyncGenerator[LlmResponse]:
    # The tools offered say which agent is asking; the last function response, the next step.
    parts = [p for c in llm_request.contents for p in c.parts or []]
    last = next((p.function_response for p in reversed(parts) if p.function_response), None)
    result = (last.response if last else None) or {}
    tool = next((t for t in ('roll_die', 'check_prime') if t in llm_request.tools_dict), None)
    step: str | types.FunctionCall
    if tool and last is None:
      # A sub-agent's only input is its JSON request, which matches its tool's arguments.
      step = types.FunctionCall(name=tool, args=json.loads(parts[0].text or '{}'))
    elif tool:
      step = json.dumps(result)
    elif last is None:
      step = types.FunctionCall(name='roll_agent', args={'sides': 6})
    elif last.name == 'roll_agent':
      roll = json.loads(result['result'])['roll']
      step = types.FunctionCall(name='prime_agent', args={'nums': [roll]})
    else:
      step = f'Checked the roll: {result["result"]}'
    part = types.Part(text=step) if isinstance(step, str) else types.Part(function_call=step)
    yield LlmResponse(content=types.Content(role='model', parts=[part]), usage_metadata=USAGE)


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
    agent.root_agent.model = ScriptedLlm()
  maybe_set_otel_providers(otel_resource=Resource.create({'service.name': agent.app.name}))
  asyncio.run(run(args.prompt))
