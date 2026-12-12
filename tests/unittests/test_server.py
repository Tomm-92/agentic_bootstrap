"""The deployed HTTP entry point: health, OIDC bearer auth, sessions bound to the token's sub."""

import os
import re
import time
from pathlib import Path

import httpx
import pytest
from conftest import say
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from joserfc import jwt
from joserfc.jwk import KeySet, RSAKey
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

from app import agent, server

ISSUER = 'https://idp.example.com/pool'
JWKS_URI = f'{ISSUER}/jwks'
KEY = RSAKey.generate_key(2048, parameters={'kid': 'k1'})
OTHER_KEY = RSAKey.generate_key(2048, parameters={'kid': 'k1'})


def token(key=KEY, kid='k1', **overrides):
  claims = {'iss': ISSUER, 'sub': 'alice', 'aud': 'agents', 'exp': int(time.time()) + 300}
  claims = {k: v for k, v in {**claims, **overrides}.items() if v is not None}
  return jwt.encode({'alg': 'RS256', 'kid': kid}, claims, key)


def auth(value):
  return {'Authorization': f'Bearer {value}'}


@pytest.fixture
def fetched(monkeypatch):
  """Serves the issuer's discovery document and key set, and records each fetch."""
  urls = []
  jwks = {'keys': KeySet([KEY]).as_dict()['keys']}

  async def fetch_json(url):
    urls.append(url)
    return {'jwks_uri': JWKS_URI} if url.endswith('openid-configuration') else jwks

  monkeypatch.setattr(server, 'fetch_json', fetch_json)
  return urls


@pytest.fixture
def client(fetched):
  del fetched  # Requested for its patch.
  state = server.api.state
  state.issuer, state.audience, state.keys = ISSUER, 'agents', None
  state.fetched_at = float('-inf')
  state.runner = Runner(app=agent.app, session_service=InMemorySessionService())
  return TestClient(server.api)


def test_health_needs_no_token_and_no_store(client):
  del server.api.state.runner
  response = client.get('/healthz')
  assert (response.status_code, response.json()) == (200, {'status': 'ok'})


@pytest.mark.parametrize('path', ['/docs', '/openapi.json', '/redoc', '/list-apps'])
def test_only_the_three_routes_exist(client, path):
  assert client.get(path).status_code == 404


@pytest.mark.parametrize(
  'headers',
  [
    pytest.param({}, id='none'),
    pytest.param(auth('not-a-jwt'), id='garbage'),
    pytest.param(auth(token(key=OTHER_KEY)), id='bad-signature'),
    pytest.param(auth(token(iss='https://evil.example.com')), id='wrong-issuer'),
    pytest.param(auth(token(exp=int(time.time()) - 10)), id='expired'),
    pytest.param(auth(token(sub=None)), id='no-sub'),
    pytest.param(auth(token(aud='other')), id='wrong-aud'),
    pytest.param(auth(token(aud=None, scope='other/invoke')), id='wrong-scope'),
    pytest.param({'Authorization': f'Basic {token()}'}, id='not-bearer'),
  ],
)
def test_bad_token_is_a_bare_401(client, headers):
  response = client.post('/sessions', headers=headers)
  assert response.status_code == 401
  assert response.json() == {'detail': 'Unauthorized'}


@pytest.mark.parametrize(
  'claims', [{'aud': 'agents'}, {'aud': ['x', 'agents']}, {'aud': None, 'scope': 'agents/invoke'}]
)
def test_audience_or_cognito_scope_is_accepted(client, claims):
  assert client.post('/sessions', headers=auth(token(**claims))).status_code == 200


def test_unknown_kid_refetches_the_keys_at_most_once_a_minute(client, fetched):
  client.post('/sessions', headers=auth(token()))
  assert client.post('/sessions', headers=auth(token(kid='rotated'))).status_code == 401
  assert len(fetched) == 2
  server.api.state.fetched_at -= server.REFRESH_SECONDS
  assert client.post('/sessions', headers=auth(token(kid='rotated'))).status_code == 401
  assert fetched == [f'{ISSUER}/.well-known/openid-configuration', JWKS_URI] * 2


def test_bad_signature_does_not_refetch(client, fetched):
  client.post('/sessions', headers=auth(token()))
  client.post('/sessions', headers=auth(token(key=OTHER_KEY)))
  assert len(fetched) == 2


def test_unreachable_issuer_is_503(client, monkeypatch):
  async def down(url):
    raise httpx.ConnectError(url)

  monkeypatch.setattr(server, 'fetch_json', down)
  assert client.post('/sessions', headers=auth(token())).status_code == 503


@pytest.mark.xfail(
  strict=True, reason='with no keys cached, every request refetches from an unreachable issuer'
)
def test_unreachable_issuer_is_fetched_at_most_once_a_minute(client, monkeypatch):
  urls = []

  async def down(url):
    urls.append(url)
    raise httpx.ConnectError(url)

  monkeypatch.setattr(server, 'fetch_json', down)
  assert client.post('/sessions', headers=auth('garbage')).status_code == 503
  assert client.post('/sessions', headers=auth(token())).status_code == 503
  assert len(urls) == 1


@pytest.mark.xfail(strict=True, reason='a message of any size reaches the model (COST-001)')
def test_an_oversized_message_never_reaches_the_model(client, fake_llm):
  bearer = token()
  session_id = client.post('/sessions', headers=auth(bearer)).json()['id']
  response = client.post(
    f'/sessions/{session_id}/messages', headers=auth(bearer), json={'text': 'x' * 10_001}
  )
  assert response.status_code == 422
  assert fake_llm.requests == []


def test_session_belongs_to_the_token_sub(client, fake_llm, telemetry):
  exporter, _ = telemetry
  bearer = token()
  session_id = client.post('/sessions', headers=auth(bearer)).json()['id']
  fake_llm.script = [say('Rolled a 4.')]
  response = client.post(
    f'/sessions/{session_id}/messages', headers=auth(bearer), json={'text': 'Roll a die'}
  )
  assert response.json() == {'reply': 'Rolled a 4.'}
  service = server.api.state.runner.session_service
  stored = service.sessions['app']['alice'][session_id]
  assert bearer not in str(stored.model_dump())
  assert all(bearer not in str(span.attributes) for span in exporter.get_finished_spans())


def test_another_users_session_is_404(client):
  session_id = client.post('/sessions', headers=auth(token())).json()['id']
  response = client.post(
    f'/sessions/{session_id}/messages', headers=auth(token(sub='mallory')), json={'text': 'Hi'}
  )
  assert response.status_code == 404


def test_database_url_quotes_credentials():
  env = {
    'PGUSER': 'agent_admin',
    'PGPASSWORD': 'p@ss/word:%',
    'PGHOST': 'db.internal',
    'PGPORT': '5432',
    'PGDATABASE': 'agent_sessions',
  }
  url = server.database_url(env)
  assert (
    url == 'postgresql+asyncpg://agent_admin:p%40ss%2Fword%3A%25@db.internal:5432/agent_sessions'
  )


def test_database_url_needs_every_pg_variable():
  with pytest.raises(KeyError, match='PGPASSWORD'):
    server.database_url({'PGUSER': 'u', 'PGHOST': 'h', 'PGPORT': '1', 'PGDATABASE': 'd'})


def test_image_exports_otlp_to_the_sidecars_http_port(monkeypatch):
  # ADK's exporters speak OTLP/HTTP: the sidecar takes that on 4318, not agent-service's 4317.
  dockerfile = (Path(__file__).parents[2] / 'Dockerfile').read_text()
  endpoints = dict(re.findall(r'(OTEL_EXPORTER_OTLP_\w+_ENDPOINT)=(\S+)', dockerfile))
  monkeypatch.setenv('OTEL_EXPORTER_OTLP_ENDPOINT', 'http://localhost:4317')
  for name, value in endpoints.items():
    monkeypatch.setenv(name, value)
  assert OTLPSpanExporter()._endpoint == 'http://localhost:4318/v1/traces'
  assert OTLPMetricExporter()._endpoint == 'http://localhost:4318/v1/metrics'


@pytest.mark.asyncio
async def test_startup_drops_the_grpc_endpoint_and_reads_the_platform_env(monkeypatch, telemetry):
  del telemetry  # Providers are already set, so ADK's setup leaves them alone.
  env = {'OIDC_ISSUER': ISSUER, 'OIDC_AUDIENCE': 'agents', 'PGUSER': 'u', 'PGPASSWORD': 'p'}
  env |= {'PGHOST': 'db', 'PGPORT': '5432', 'PGDATABASE': 'd'}
  for name, value in {**env, 'OTEL_EXPORTER_OTLP_ENDPOINT': 'http://localhost:4317'}.items():
    monkeypatch.setenv(name, value)
  app = FastAPI()
  async with server.lifespan(app):
    assert 'OTEL_EXPORTER_OTLP_ENDPOINT' not in os.environ
    assert (app.state.issuer, app.state.audience) == (ISSUER, 'agents')
