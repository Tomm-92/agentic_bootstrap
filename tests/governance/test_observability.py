"""DATA-001: the telemetry stack sends data only to allowlisted services."""

import json
from pathlib import Path

import pytest
import yaml

PROJECT = Path(__file__).parent.parent.parent
STACK = PROJECT / 'observability'
COLLECTOR = yaml.safe_load((STACK / 'collector.yaml').read_text())
COMPOSE = yaml.safe_load((STACK / 'compose.yaml').read_text())
SERVICES = yaml.safe_load((PROJECT / 'governance/allowlists/services.yaml').read_text())


def test_collector_exporters_match_the_allowlist():
  endpoints = [exporter['endpoint'] for exporter in COLLECTOR['exporters'].values()]
  assert sorted(endpoints) == sorted(SERVICES['telemetry_exporters'])


def test_every_pipeline_uses_only_those_exporters():
  pipelines = COLLECTOR['service']['pipelines'].values()
  assert {exporter for pipeline in pipelines for exporter in pipeline['exporters']} == set(
    COLLECTOR['exporters']
  )


@pytest.mark.parametrize('name', COMPOSE['services'])
def test_compose_service_is_pinned_and_local(name):
  service = COMPOSE['services'][name]
  tag = service['image'].rsplit(':', 1)[1]
  assert tag[-1].isdigit(), service['image']
  assert all(port.startswith('127.0.0.1:') for port in service['ports'])
  assert service['restart'] == 'unless-stopped'


def test_compose_project_has_its_own_name():
  assert COMPOSE['name'] == 'agentic_bootstrap-observability'


def test_prometheus_receives_otlp():
  assert '--web.enable-otlp-receiver' in COMPOSE['services']['prometheus']['command']


@pytest.mark.parametrize('name', ['governance', 'build'])
def test_dashboard_parses(name):
  assert json.loads((STACK / f'grafana/dashboards/{name}.json').read_text())['panels']


def test_build_dashboard_selects_a_run():
  # Spec 202612042212TW: every panel is filtered to one build.run.
  build = json.loads((STACK / 'grafana/dashboards/build.json').read_text())
  assert [v['label'] for v in build['templating']['list']] == ['build.run']


@pytest.mark.xfail(
  strict=True,
  reason='Claude Code tags every signal with user.email, user.id and organization.id',
)
def test_collector_drops_user_identity():
  actions = COLLECTOR['processors']['attributes/identity']['actions']
  assert {a['key'] for a in actions if a['action'] == 'delete'} == {
    'user.email',
    'user.id',
    'organization.id',
    'user.account_uuid',
  }
  for pipeline in COLLECTOR['service']['pipelines'].values():
    assert pipeline['processors'] == ['attributes/identity', 'batch']


@pytest.mark.xfail(
  strict=True,
  reason='the run-total panel joins target_info, which drops or duplicates sessions',
)
def test_build_dashboard_totals_do_not_join_target_info():
  build = json.loads((STACK / 'grafana/dashboards/build.json').read_text())
  exprs = [t.get('expr', '') for p in build['panels'] for t in p.get('targets', [])]
  assert not [e for e in exprs if 'target_info' in e]
