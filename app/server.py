"""The deployed agent's HTTP entry point: a health check, OIDC bearer auth and sessions.

agentic_infra's agent-service runs it (spec 202612061123TM). The caller's token `sub` is the
only user id a session ever gets.
"""

import os
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.adk.runners import Runner
from google.adk.sessions.database_session_service import DatabaseSessionService
from google.genai import types
from joserfc import jwt
from joserfc.errors import InvalidKeyIdError, JoseError
from joserfc.jwk import KeySet
from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from pydantic import BaseModel
from sqlalchemy import URL

from . import agent

UNAUTHORIZED = HTTPException(401, 'Unauthorized', headers={'WWW-Authenticate': 'Bearer'})


def database_url(env: Mapping[str, str]) -> str:
  """The session store from agent-service's PG* variables. A missing one stops startup."""
  url = URL.create(
    'postgresql+asyncpg',
    username=env['PGUSER'],
    password=env['PGPASSWORD'],
    host=env['PGHOST'],
    port=int(env['PGPORT']),
    database=env['PGDATABASE'],
  )
  return url.render_as_string(hide_password=False)


def set_telemetry() -> None:
  # ADK exports OTLP over HTTP, so the exporters read the signal-specific endpoints the
  # Dockerfile points at the sidecar's HTTP port. ADK's maybe_set_otel_providers would also
  # send logs to the generic endpoint, which agent-service sets to the gRPC port.
  tracer_provider = TracerProvider()
  tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
  trace.set_tracer_provider(tracer_provider)
  reader = PeriodicExportingMetricReader(OTLPMetricExporter())
  metrics.set_meter_provider(MeterProvider(metric_readers=[reader]))


@asynccontextmanager
async def lifespan(api: FastAPI) -> AsyncIterator[None]:
  set_telemetry()
  api.state.issuer = os.environ['OIDC_ISSUER']
  api.state.audience = os.environ['OIDC_AUDIENCE']
  api.state.keys = None
  service = DatabaseSessionService(database_url(os.environ), connect_args={'ssl': 'require'})
  api.state.runner = Runner(app=agent.app, session_service=service)
  yield
  await api.state.runner.close()


api = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)


async def fetch_json(url: str) -> Any:  # noqa: ANN401 - JSON from the issuer
  async with httpx.AsyncClient(timeout=10) as client:
    response = await client.get(url)
    response.raise_for_status()
    return response.json()


async def _key_set(request: Request, refresh: bool) -> KeySet:
  state = request.app.state
  if refresh or state.keys is None:
    try:
      config = await fetch_json(f'{state.issuer}/.well-known/openid-configuration')
      state.keys = KeySet.import_key_set(await fetch_json(config['jwks_uri']))
    except (httpx.HTTPError, KeyError, ValueError) as error:
      raise HTTPException(503, 'Identity provider unavailable') from error
  keys: KeySet = state.keys
  return keys


async def caller(
  request: Request,
  credentials: Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
  ],
) -> str:
  """Returns the verified token's `sub`. Any failure is a bare 401."""
  if credentials is None:
    raise UNAUTHORIZED
  state = request.app.state
  try:
    try:
      token = jwt.decode(credentials.credentials, await _key_set(request, False), ['RS256'])
    except InvalidKeyIdError:  # The issuer rotated its keys.
      token = jwt.decode(credentials.credentials, await _key_set(request, True), ['RS256'])
    claims = token.claims
    jwt.JWTClaimsRegistry(
      iss={'essential': True, 'value': state.issuer},
      sub={'essential': True},
      exp={'essential': True},
    ).validate(claims)
  except JoseError as error:
    raise UNAUTHORIZED from error
  aud = claims.get('aud')
  # Cognito access tokens carry no aud: the audience shows as the scope <audience>/invoke.
  scopes = claims.get('scope')
  if state.audience not in ([aud] if isinstance(aud, str) else aud or []) and not (
    isinstance(scopes, str) and f'{state.audience}/invoke' in scopes.split()
  ):
    raise UNAUTHORIZED
  sub: str = claims['sub']
  return sub


Caller = Annotated[str, Depends(caller)]


class Message(BaseModel):
  text: str


@api.get('/healthz')
async def healthz() -> dict[str, str]:
  return {'status': 'ok'}


@api.post('/sessions')
async def create_session(request: Request, user: Caller) -> dict[str, str]:
  runner: Runner = request.app.state.runner
  session = await runner.session_service.create_session(app_name=runner.app_name, user_id=user)
  return {'id': session.id}


@api.post('/sessions/{session_id}/messages')
async def send_message(
  session_id: str, message: Message, request: Request, user: Caller
) -> dict[str, str]:
  runner: Runner = request.app.state.runner
  session = await runner.session_service.get_session(
    app_name=runner.app_name, user_id=user, session_id=session_id
  )
  if session is None:
    raise HTTPException(404, 'Not found')
  content = types.Content(role='user', parts=[types.Part(text=message.text)])
  reply = ''
  async for event in runner.run_async(user_id=user, session_id=session_id, new_message=content):
    if event.is_final_response() and event.content and event.content.parts:
      reply = ''.join(part.text or '' for part in event.content.parts)
  return {'reply': reply}
