"""The deployed agent's HTTP entry point: a health check, OIDC bearer auth and sessions.

agentic_infra's agent-service runs it (spec 202612061123TM). The caller's token `sub` is the
only user id a session ever gets.
"""

import os
import time
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Annotated, Any

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.datastructures import State
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.adk.runners import Runner
from google.adk.sessions.database_session_service import DatabaseSessionService
from google.adk.telemetry.setup import maybe_set_otel_providers
from google.genai import types
from joserfc import jwt
from joserfc.errors import InvalidKeyIdError, JoseError
from joserfc.jwk import KeySet
from pydantic import BaseModel, Field
from sqlalchemy import URL

from . import agent

UNAUTHORIZED = HTTPException(401, 'Unauthorized', headers={'WWW-Authenticate': 'Bearer'})
# A token with an unknown kid refreshes the issuer's keys. Without a limit, any caller could
# make every request fetch from the issuer.
REFRESH_SECONDS = 60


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


@asynccontextmanager
async def lifespan(api: FastAPI) -> AsyncIterator[None]:
  # agent-service points the generic OTLP endpoint at the sidecar's gRPC port, but ADK exports
  # over HTTP. With it gone, ADK exports traces and metrics to the HTTP endpoints the Dockerfile
  # sets, and no logs (docs/contract-requests/202612061123TM-otlp-http-port.md).
  os.environ.pop('OTEL_EXPORTER_OTLP_ENDPOINT', None)
  maybe_set_otel_providers()
  api.state.issuer = os.environ['OIDC_ISSUER']
  api.state.audience = os.environ['OIDC_AUDIENCE']
  api.state.keys = None
  api.state.fetched_at = float('-inf')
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


async def _key_set(state: State, refresh: bool) -> KeySet:
  due = time.monotonic() - state.fetched_at > REFRESH_SECONDS
  if (state.keys is None or refresh) and due:
    state.fetched_at = time.monotonic()
    try:
      config = await fetch_json(f'{state.issuer}/.well-known/openid-configuration')
      state.keys = KeySet.import_key_set(await fetch_json(config['jwks_uri']))
    except (httpx.HTTPError, KeyError, ValueError) as error:
      raise HTTPException(503, 'Identity provider unavailable') from error
  if state.keys is None:  # The issuer was unreachable, and the next try isn't due yet.
    raise HTTPException(503, 'Identity provider unavailable')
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
      token = jwt.decode(credentials.credentials, await _key_set(state, False), ['RS256'])
    except InvalidKeyIdError:  # The issuer may have rotated its keys.
      token = jwt.decode(credentials.credentials, await _key_set(state, True), ['RS256'])
    claims = token.claims
    jwt.JWTClaimsRegistry(
      iss={'essential': True, 'value': state.issuer},
      sub={'essential': True},
      exp={'essential': True},
    ).validate(claims)
  except JoseError as error:
    raise UNAUTHORIZED from error
  aud, scope = claims.get('aud'), claims.get('scope')
  audiences = [aud] if isinstance(aud, str) else aud or []
  # Cognito access tokens carry no aud: the audience shows as the scope <audience>/invoke.
  scopes = scope.split() if isinstance(scope, str) else []
  if state.audience not in audiences and f'{state.audience}/invoke' not in scopes:
    raise UNAUTHORIZED
  sub: str = claims['sub']
  return sub


Caller = Annotated[str, Depends(caller)]


class Message(BaseModel):
  # The budget never refuses a session's first call, so this bounds what that call can spend.
  text: str = Field(max_length=10_000)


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
