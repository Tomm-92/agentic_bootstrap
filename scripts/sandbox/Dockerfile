# SBX-001: the verification sandbox, with only Python, gitleaks and the stage scripts.
# scripts/verify.sh builds and runs it. gitleaks is the version CI uses.
FROM scratch AS gitleaks-amd64
ADD --checksum=sha256:551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz /gitleaks.tar.gz

FROM scratch AS gitleaks-arm64
ADD --checksum=sha256:e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080 https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_arm64.tar.gz /gitleaks.tar.gz

FROM gitleaks-${TARGETARCH} AS archive

FROM python:3.14.10-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS base

FROM base AS unpack
COPY --from=archive /gitleaks.tar.gz /
RUN tar -xzf /gitleaks.tar.gz -C /usr/local/bin gitleaks

FROM base
COPY --from=unpack /usr/local/bin/gitleaks /usr/local/bin/
COPY *.py /srv/scripts/sandbox/
WORKDIR /srv
USER 10001
ENTRYPOINT ["python", "-m", "scripts.sandbox.run_stages"]
