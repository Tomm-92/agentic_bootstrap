"""DATA-001, EVID-001, GOV-005 and SEC-002: the served API, with a test key and no network."""

import io
import json
import logging
import time
import urllib.request

import jwt
import pytest
from conftest import say
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from google.adk.cli.fast_api import get_fast_api_app
from starlette.routing import Route, WebSocketRoute
from starlette.websockets import WebSocketDisconnect

from app import serve
from app.governance import GovernanceError, governance_hash

ISSUER = 'https://issuer.example.com'
AUDIENCE = 'agents'
ORIGIN = 'https://app.example.com'
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
JWKS = {
  'keys': [
    {**jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True), 'kid': 'k1'},
  ]
}
SESSIONS = '/apps/app/users/alice/sessions'

# The routes ADK 2.14.0 registers with web=False. An upgrade that adds one fails here, so a
# new route is reviewed before it can be served (spec Concern 3).
ADK_ROUTES = {
  ('GET', '/openapi.json'),
  ('GET', '/docs'),
  ('GET', '/docs/oauth2-redirect'),
  ('GET', '/redoc'),
  ('GET', '/health'),
  ('GET', '/version'),
  ('POST', '/agent-identity/finalize'),
  ('GET', '/list-apps'),
  ('GET', '/apps/{app_name}/app-info'),
  ('GET', '/apps/{app_name}/users/{user_id}/sessions/{session_id}'),
  ('GET', '/apps/{app_name}/users/{user_id}/sessions'),
  ('POST', '/apps/{app_name}/users/{user_id}/sessions/{session_id}'),
  ('POST', '/apps/{app_name}/users/{user_id}/sessions'),
  ('DELETE', '/apps/{app_name}/users/{user_id}/sessions/{session_id}'),
  ('PATCH', '/apps/{app_name}/users/{user_id}/sessions/{session_id}'),
  ('POST', '/apps/{app_name}/users/{user_id}/sessions/{session_id}/rewind'),
  (
    'GET',
    '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts/{artifact_name:path}/versions/{version_id}/metadata',
  ),
  (
    'GET',
    '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts/{artifact_name:path}/versions/metadata',
  ),
  ('POST', '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts'),
  (
    'GET',
    '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts/{artifact_name:path}/versions/{version_id}',
  ),
  ('GET', '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts'),
  (
    'GET',
    '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts/{artifact_name:path}/versions',
  ),
  ('GET', '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts/{artifact_name:path}'),
  (
    'DELETE',
    '/apps/{app_name}/users/{user_id}/sessions/{session_id}/artifacts/{artifact_name:path}',
  ),
  ('PATCH', '/apps/{app_name}/users/{user_id}/memory'),
  ('POST', '/run'),
  ('POST', '/run_sse'),
  ('WEBSOCKET', '/run_live'),
}


def token(key=KEY, algorithm='RS256', drop=(), exp_in=300, nbf_in=None, **changes):
  """A signed token. Times are seconds from now, so a token is built when its test runs."""
  now = int(time.time())
  claims = {'iss': ISSUER, 'sub': 'alice', 'aud': AUDIENCE, 'exp': now + exp_in, **changes}
  if nbf_in is not None:
    claims['nbf'] = now + nbf_in
  claims = {k: v for k, v in claims.items() if k not in drop}
  return jwt.encode(claims, key, algorithm=algorithm, headers={'kid': 'k1'})


def bearer(value=None):
  return {'Authorization': f'Bearer {value or token()}'}


@pytest.fixture
def issuer(monkeypatch):
  """Serves the issuer's discovery document and JWKS in place of the network."""
  discovery = f'{ISSUER}/.well-known/openid-configuration'

  def urlopen(url, **_):
    assert url == discovery
    return io.BytesIO(json.dumps({'jwks_uri': f'{ISSUER}/jwks'}).encode())

  def fetch_data(client):
    assert client.uri == f'{ISSUER}/jwks'
    return JWKS

  monkeypatch.setattr(urllib.request, 'urlopen', urlopen)
  # PyJWKClient opens its own connection; key selection and checks still run for real.
  monkeypatch.setattr(jwt.PyJWKClient, 'fetch_data', fetch_data)


@pytest.fixture
def client(issuer, telemetry, tmp_path):
  del issuer, telemetry  # Needed first: the stubbed issuer, and the global span exporter.
  store = f'sqlite+aiosqlite:///{tmp_path / "sessions.db"}'
  with TestClient(serve.build_app(ISSUER, AUDIENCE, store, [ORIGIN])) as test_client:
    yield test_client


def test_adk_registers_the_pinned_routes(telemetry, tmp_path):
  # telemetry first: ADK sets the global OTel providers if nothing has, and only one is kept.
  del telemetry
  api = get_fast_api_app(
    agents_dir=str(serve.REPO),
    session_service_uri=f'sqlite+aiosqlite:///{tmp_path / "s.db"}',
    web=False,
    use_local_storage=False,
  )
  assert all(isinstance(route, Route | WebSocketRoute) for route in api.routes)
  routes = {
    (method, route.path)
    for route in api.routes
    if isinstance(route, Route)
    for method in (route.methods or set()) - {'HEAD'}
  }
  routes |= {('WEBSOCKET', r.path) for r in api.routes if isinstance(r, WebSocketRoute)}
  assert routes == ADK_ROUTES


# --- /health ---------------------------------------------------------------------------


def test_health_is_open_and_returns_the_hash(client):
  response = client.get('/health')
  assert response.status_code == 200
  assert response.json()['governance_sha'] == governance_hash(serve.REPO)


def test_health_fails_once_governance_is_unusable(client, monkeypatch, tmp_path):
  monkeypatch.setattr(serve, 'REPO', tmp_path)  # No .git and no seal.
  assert client.get('/health').status_code == 503


def test_startup_refuses_unusable_governance(issuer, monkeypatch, tmp_path):
  del issuer
  monkeypatch.setattr(serve, 'REPO', tmp_path)
  with pytest.raises(GovernanceError):
    serve.build_app(ISSUER, AUDIENCE, f'sqlite+aiosqlite:///{tmp_path / "s.db"}', [])


# --- Tokens ----------------------------------------------------------------------------


def test_a_request_without_a_token_is_refused(client):
  response = client.get(SESSIONS)
  assert response.status_code == 401
  assert response.headers['WWW-Authenticate'] == 'Bearer'


@pytest.mark.parametrize(
  'claims',
  [
    {},
    {'aud': ['other', AUDIENCE]},
    {'drop': ['aud'], 'scope': f'openid {AUDIENCE}/invoke'},
    {'exp_in': -30},
    {'nbf_in': 30},
  ],
  ids=['aud', 'aud-list', 'cognito-scope', 'exp-in-leeway', 'nbf-in-leeway'],
)
def test_a_valid_token_is_accepted(client, claims):
  assert client.get(SESSIONS, headers=bearer(token(**claims))).status_code == 200


@pytest.mark.parametrize(
  'claims',
  [
    {'aud': 'other', 'scope': f'{AUDIENCE}/invoke'},
    {'aud': []},
    {'drop': ['aud'], 'scope': 'other/invoke'},
    {'drop': ['aud']},
    {'iss': 'https://evil.example.com'},
    {'exp_in': -120},
    {'nbf_in': 120},
    {'drop': ['exp']},
    {'drop': ['sub']},
    {'key': OTHER_KEY},
    {'key': 'a-shared-secret-that-is-long-enough-for-hs256', 'algorithm': 'HS256'},
  ],
  ids=[
    'wrong-aud-with-scope',
    'empty-aud',
    'wrong-scope',
    'no-aud-no-scope',
    'wrong-issuer',
    'expired',
    'not-yet-valid',
    'no-exp',
    'no-sub',
    'wrong-key',
    'hs256',
  ],
)
def test_an_invalid_token_is_refused(client, claims):
  assert client.get(SESSIONS, headers=bearer(token(**claims))).status_code == 401


@pytest.mark.parametrize('header', ['Bearer not-a-token', 'Bearer ', 'Basic {token}'])
def test_a_malformed_authorization_header_is_refused(client, header):
  headers = {'Authorization': header.format(token=token())}
  assert client.get(SESSIONS, headers=headers).status_code == 401


# --- Users -----------------------------------------------------------------------------


def test_the_caller_creates_lists_and_reads_their_own_sessions(client):
  created = client.post(SESSIONS, headers=bearer(), json={})
  assert created.status_code == 200
  session_id = created.json()['id']
  listed = client.get(SESSIONS, headers=bearer())
  assert [s['id'] for s in listed.json()] == [session_id]
  assert client.get(f'{SESSIONS}/{session_id}', headers=bearer()).status_code == 200


@pytest.mark.parametrize('method', ['GET', 'POST'])
def test_another_users_sessions_are_forbidden(client, method):
  response = client.request(method, '/apps/app/users/bob/sessions', headers=bearer(), json={})
  assert response.status_code == 403


@pytest.mark.parametrize('path', ['/run', '/run_sse'])
@pytest.mark.parametrize(
  'names',
  [
    {'user_id': 'bob'},
    {'userId': 'bob'},
    {'user_id': 'alice', 'userId': 'bob'},
    {'user_id': ['x']},
  ],
)
def test_a_run_for_another_user_is_forbidden(client, path, names):
  body = {'app_name': 'app', 'session_id': 's', **names}
  assert client.post(path, headers=bearer(), json=body).status_code == 403


def test_a_streamed_run_for_the_caller_completes(client, fake_llm):
  fake_llm.script = [say('Rolled a 4.')]
  session_id = client.post(SESSIONS, headers=bearer(), json={}).json()['id']
  message = {'role': 'user', 'parts': [{'text': 'Roll a die.'}]}
  body = {'app_name': 'app', 'user_id': 'alice', 'session_id': session_id, 'new_message': message}
  response = client.post('/run_sse', headers=bearer(), json=body)
  assert response.status_code == 200
  assert 'Rolled a 4.' in response.text
  stored = client.get(f'{SESSIONS}/{session_id}', headers=bearer()).json()
  assert stored['events'][-1]['customMetadata']['governance_sha'] == governance_hash(serve.REPO)


def test_a_run_for_the_caller_reaches_adk(client):
  body = {'app_name': 'app', 'user_id': 'alice', 'session_id': 'missing'}
  response = client.post('/run', headers=bearer(), json=body)
  assert response.status_code == 404
  assert 'Session not found' in response.text


# --- Routes ----------------------------------------------------------------------------


@pytest.mark.parametrize(
  ('method', 'path'),
  [
    ('DELETE', f'{SESSIONS}/s'),
    ('PATCH', f'{SESSIONS}/s'),
    ('POST', f'{SESSIONS}/s/rewind'),
    ('GET', f'{SESSIONS}/s/artifacts'),
    ('PATCH', '/apps/app/users/alice/memory'),
    ('GET', '/apps/app/app-info'),
    ('GET', '/list-apps'),
    ('GET', '/version'),
    ('GET', '/docs'),
    ('GET', '/openapi.json'),
    ('POST', '/agent-identity/finalize'),
    ('GET', '/run_live'),
    ('GET', '/dev-ui/'),
  ],
)
def test_every_other_route_is_not_found(client, method, path):
  assert client.request(method, path, headers=bearer()).status_code == 404


def test_run_live_is_refused(client):
  with (
    pytest.raises(WebSocketDisconnect),
    client.websocket_connect('/run_live?app_name=app&user_id=alice&session_id=s'),
  ):
    pass


# --- CORS ------------------------------------------------------------------------------


def _preflight(client, origin):
  headers = {'Origin': origin, 'Access-Control-Request-Method': 'POST'}
  return client.options('/run', headers=headers)


def test_a_listed_origin_passes_preflight(client):
  assert _preflight(client, ORIGIN).headers['access-control-allow-origin'] == ORIGIN


def test_another_origin_fails_preflight(client):
  assert 'access-control-allow-origin' not in _preflight(client, 'https://evil.example.com').headers


@pytest.mark.parametrize('origin', ['*', 'https://*.example.com', 'regex:.*'])
def test_a_wildcard_origin_is_refused(issuer, tmp_path, origin):
  del issuer
  with pytest.raises(SystemExit, match='ALLOW_ORIGINS'):
    serve.build_app(ISSUER, AUDIENCE, f'sqlite+aiosqlite:///{tmp_path / "s.db"}', [origin])


def test_a_non_https_issuer_is_refused(tmp_path):
  with pytest.raises(SystemExit, match='OIDC_ISSUER'):
    serve.build_app('http://issuer.example.com', AUDIENCE, f'sqlite:///{tmp_path}', [])


# --- Settings --------------------------------------------------------------------------

SECRET = 's3cret-password'  # noqa: S105 - a fake, to prove errors never echo the URL
ENV = {
  'OIDC_ISSUER': ISSUER,
  'OIDC_AUDIENCE': AUDIENCE,
  'SESSION_STORE_URL': f'postgresql+asyncpg://agent:{SECRET}@db.example.com/sessions?ssl=require',
  'ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS': 'false',
  'ALLOW_ORIGINS': f'{ORIGIN},https://other.example.com',
}


def _settings(monkeypatch, **changes):
  for name, value in {**ENV, **changes}.items():
    if value is None:
      monkeypatch.delenv(name, raising=False)
    else:
      monkeypatch.setenv(name, value)
  return serve.settings_from_env()


def test_settings_come_from_the_environment(monkeypatch):
  settings = _settings(monkeypatch)
  assert settings['allow_origins'] == [ORIGIN, 'https://other.example.com']
  assert settings['session_store_url'] == ENV['SESSION_STORE_URL']


@pytest.mark.parametrize(
  ('changes', 'named'),
  [
    ({'OIDC_ISSUER': None}, 'OIDC_ISSUER'),
    ({'OIDC_AUDIENCE': None}, 'OIDC_AUDIENCE'),
    ({'SESSION_STORE_URL': None}, 'SESSION_STORE_URL'),
    ({'SESSION_STORE_URL': f'postgresql://agent:{SECRET}@db/s?ssl=require'}, 'SESSION_STORE_URL'),
    ({'SESSION_STORE_URL': f'sqlite+aiosqlite:///tmp/{SECRET}.db'}, 'SESSION_STORE_URL'),
    ({'SESSION_STORE_URL': f'postgresql+asyncpg://agent:{SECRET}@db/s'}, 'SESSION_STORE_URL'),
    (
      {'SESSION_STORE_URL': f'postgresql+asyncpg://agent:{SECRET}@db/s?ssl=disable'},
      'SESSION_STORE_URL',
    ),
    ({'ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS': None}, 'ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS'),
    ({'ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS': 'true'}, 'ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS'),
  ],
)
def test_startup_refuses_unsafe_settings_without_echoing_them(monkeypatch, changes, named):
  with pytest.raises(SystemExit) as refusal:
    _settings(monkeypatch, **changes)
  assert named in str(refusal.value)
  assert SECRET not in str(refusal.value)


# --- The token stays out of evidence ---------------------------------------------------


def test_the_token_never_reaches_logs_spans_or_events(client, telemetry, caplog):
  caplog.set_level(logging.DEBUG)
  exporter, _ = telemetry
  exporter.clear()
  value = token()
  session_id = client.post(SESSIONS, headers=bearer(value), json={}).json()['id']
  body = {'app_name': 'app', 'user_id': 'alice', 'session_id': 'missing'}
  client.post('/run', headers=bearer(value), json=body)
  stored = client.get(f'{SESSIONS}/{session_id}', headers=bearer(value)).text
  assert value not in caplog.text
  assert value not in stored
  for span in exporter.get_finished_spans():
    assert value not in json.dumps(dict(span.attributes or {}), default=str)
