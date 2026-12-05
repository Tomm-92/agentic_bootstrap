"""Serves the agent on ADK's API server for agentic_infra, behind OIDC bearer tokens.

`python -m app.serve` runs it in the release image. Local runs use scripts/local_session.py
or `adk web`, which never come through here.
"""

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import jwt
import uvicorn
from google.adk.cli.fast_api import get_fast_api_app
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .governance import GovernanceError, governance_hash

REPO = Path(__file__).parent.parent
# Creating, listing and reading sessions. Every other ADK route is refused (requirement 20).
SESSIONS = re.compile(r'/apps/[^/]+/users/(?P<user>[^/]+)/sessions(?:/[^/]+)?')
RUNS = {'/run', '/run_sse'}
# ADK's request models accept both spellings of the field.
USER_FIELDS = ('user_id', 'userId')
TLS_MODES = {'require', 'verify-ca', 'verify-full'}


async def _read_body(receive: Receive) -> tuple[bytes, Receive]:
  """Reads the request body, and returns it with a receive that replays it once."""
  body = b''
  more = True
  while more:
    message = await receive()
    body += message.get('body', b'')
    more = message.get('more_body', False)
  replayed = False

  async def replay() -> Message:
    nonlocal replayed
    if replayed:
      # Streaming responses keep listening for the client's disconnect.
      return await receive()
    replayed = True
    return {'type': 'http.request', 'body': body, 'more_body': False}

  return body, replay


def _named_users(body: bytes) -> list[object]:
  # A list, not a set: a field may hold an unhashable value. ADK refuses a body that
  # isn't a JSON object, or that names no user.
  try:
    fields = json.loads(body)
  except ValueError:
    return []
  return [fields[f] for f in USER_FIELDS if f in fields] if isinstance(fields, dict) else []


class _Guard:
  """Lets through /health, and the allowed routes for a valid token's own user."""

  def __init__(self, app: ASGIApp, issuer: str, audience: str) -> None:
    self.app = app
    self.issuer = issuer
    self.audience = audience
    discovery = f'{issuer.rstrip("/")}/.well-known/openid-configuration'
    with urllib.request.urlopen(discovery, timeout=10) as response:  # noqa: S310 - build_app checks the issuer is https
      self.jwks = jwt.PyJWKClient(json.load(response)['jwks_uri'])

  def _user(self, scope: Scope) -> str | None:
    header = dict(scope['headers']).get(b'authorization', b'').decode('latin-1')
    scheme, _, token = header.partition(' ')
    if scheme.lower() != 'bearer' or not token:
      return None
    try:
      claims = jwt.decode(
        token,
        self.jwks.get_signing_key_from_jwt(token).key,
        algorithms=['RS256'],
        issuer=self.issuer,
        leeway=60,
        options={'verify_aud': False, 'require': ['exp', 'iss', 'sub']},
      )
    except jwt.PyJWTError:
      return None
    audience = claims.get('aud')
    if audience is None:
      # A Cognito access token has no aud: its audience is the resource server, in scope.
      allowed = f'{self.audience}/invoke' in str(claims.get('scope', '')).split()
    else:
      allowed = self.audience in ([audience] if isinstance(audience, str) else audience)
    return claims['sub'] if allowed else None

  async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
    if scope['type'] == 'http':
      response, receive = await self._check(scope, receive)
      if response is not None:
        await response(scope, receive, send)
        return
    elif scope['type'] != 'lifespan':
      # /run_live, the only WebSocket route, isn't served.
      await send({'type': 'websocket.close', 'code': 1008})
      return
    await self.app(scope, receive, send)

  async def _check(self, scope: Scope, receive: Receive) -> tuple[Response | None, Receive]:
    """The response that answers or refuses the request, or None to pass it to ADK."""
    method, path = scope['method'], scope['path']
    if method == 'GET' and path == '/health':
      return self._health(), receive
    session = SESSIONS.fullmatch(path)
    if not (
      (session and method in {'GET', 'POST', 'OPTIONS'})
      or (path in RUNS and method in {'POST', 'OPTIONS'})
    ):
      return Response(status_code=404), receive
    # A CORS preflight carries no token; ADK's CORS middleware answers it.
    if method == 'OPTIONS':
      return None, receive
    user = self._user(scope)
    if user is None:
      return Response(status_code=401, headers={'WWW-Authenticate': 'Bearer'}), receive
    if path in RUNS:
      body, receive = await _read_body(receive)
      named = _named_users(body)
    else:
      named = [session['user']] if session else []
    return (Response(status_code=403) if any(u != user for u in named) else None), receive

  def _health(self) -> Response:
    try:
      sha = governance_hash(REPO)
    except GovernanceError:
      # Every run would be refused, so the task is unhealthy and gets replaced.
      return JSONResponse({'status': 'governance unusable'}, status_code=503)
    return JSONResponse({'status': 'ok', 'governance_sha': sha})


def build_app(
  issuer: str, audience: str, session_store_url: str, allow_origins: list[str]
) -> ASGIApp:
  """ADK's API server, with no dev UI, behind the token and route checks."""
  if urlsplit(issuer).scheme != 'https':
    raise SystemExit('app.serve: OIDC_ISSUER must be an https URL')
  if any('*' in origin or origin.startswith('regex:') for origin in allow_origins):
    raise SystemExit('app.serve: ALLOW_ORIGINS must list exact origins, with no wildcard')
  governance_hash(REPO)  # GOV-005: refuse to start, not only to run.
  api = get_fast_api_app(
    agents_dir=str(REPO),
    session_service_uri=session_store_url,
    allow_origins=allow_origins,
    web=False,
    use_local_storage=False,
  )
  return _Guard(api, issuer, audience)


def settings_from_env() -> dict[str, Any]:
  """The settings infra passes in. Errors name the variable, never its value (SEC-002)."""
  env = os.environ
  missing = [n for n in ('OIDC_ISSUER', 'OIDC_AUDIENCE', 'SESSION_STORE_URL') if not env.get(n)]
  if missing:
    raise SystemExit(f'app.serve: {", ".join(missing)} must be set')
  store = urlsplit(env['SESSION_STORE_URL'])
  if store.scheme != 'postgresql+asyncpg':
    raise SystemExit('app.serve: SESSION_STORE_URL must be a postgresql+asyncpg URL')
  modes = parse_qs(store.query).get('ssl', [])
  if not modes or any(mode not in TLS_MODES for mode in modes):
    raise SystemExit('app.serve: SESSION_STORE_URL must set ssl=require, verify-ca or verify-full')
  if env.get('ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS') != 'false':
    raise SystemExit('app.serve: ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS must be false')
  return {
    'issuer': env['OIDC_ISSUER'],
    'audience': env['OIDC_AUDIENCE'],
    'session_store_url': env['SESSION_STORE_URL'],
    'allow_origins': [origin for origin in env.get('ALLOW_ORIGINS', '').split(',') if origin],
  }


if __name__ == '__main__':
  # All interfaces: the container's port, reached only through infra's load balancer.
  uvicorn.run(build_app(**settings_from_env()), host='0.0.0.0', port=8080)  # noqa: S104 - see above
