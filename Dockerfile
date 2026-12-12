# The product agent for agentic_infra's agent-service: linux/arm64, read-only root, /tmp only.
# scripts/package_agent.py builds it from `git archive HEAD`, so only committed files reach it.
FROM python:3.14.10-slim

ARG GOVERNANCE_SHA
ARG PORT=8080
# ADK exports OTLP over HTTP: the sidecar's HTTP receiver is 4318. agent-service's generic
# OTEL_EXPORTER_OTLP_ENDPOINT names the gRPC port, 4317 (docs/contract-requests/).
ENV PORT=${PORT} \
    HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces \
    OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:4318/v1/metrics

WORKDIR /srv
COPY requirements.txt requirements-dev.lock ./
RUN pip install --no-cache-dir -r requirements.txt -c requirements-dev.lock
COPY app/ app/
COPY governance/ governance/
# GOV-005: there is no .git in the image, so the governance layer reads this hash instead.
RUN test -n "$GOVERNANCE_SHA" && printf '%s\n' "$GOVERNANCE_SHA" > governance.sha

USER 10001
EXPOSE ${PORT}
CMD ["sh", "-c", "exec uvicorn app.server:api --host 0.0.0.0 --port \"$PORT\""]
