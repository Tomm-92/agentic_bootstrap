# syntax=docker/dockerfile:1
# Built only by scripts/release.py, from `git archive HEAD`, never from the working tree.
# python:3.14-slim, the multi-platform index; release builds linux/arm64 from it.
FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604

# Prompts stay out of spans (DATA-001). Telemetry goes only to the ADOT sidecar, over
# OTLP/HTTP, which is all ADK exports.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false \
    OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 \
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

WORKDIR /srv/agent

# Every runtime package at the version the lockfile pins. The requirement files are
# mounted for the install only, so they don't end up in the image.
RUN --mount=type=bind,source=requirements.txt,target=/tmp/pins/requirements.txt \
    --mount=type=bind,source=requirements-dev.lock,target=/tmp/pins/requirements-dev.lock \
    pip install --no-cache-dir -r /tmp/pins/requirements.txt -c /tmp/pins/requirements-dev.lock

COPY app/ app/
COPY governance/ governance/

# The image has no .git, so the governance layer checks governance/ against this seal (GOV-005).
ARG GOVERNANCE_SHA
RUN test -n "$GOVERNANCE_SHA" && printf '%s\n' "$GOVERNANCE_SHA" > governance.sha

# Root owns the code, so the agent can't change its own governance.
RUN useradd --system --no-create-home agent
USER agent

EXPOSE 8080
CMD ["python", "-m", "app.serve"]
