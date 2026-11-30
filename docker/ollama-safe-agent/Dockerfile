# ollama-safe agent: OpenCode (open source, MIT) using only the local Ollama
# server. Its policy lives in /etc/opencode/opencode.json, the system config
# that project files cannot override. Network access is limited to the
# allowlist proxy (see docker/egress-proxy).
#   docker build -t ollama-safe-agent docker/ollama-safe-agent
# Pin an exact release for repeatable builds, e.g. --build-arg OPENCODE_VERSION=2.x.y
FROM node:22-bookworm-slim
ARG OPENCODE_VERSION=2
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git ripgrep python3 make \
    && rm -rf /var/lib/apt/lists/* \
    && npm install -g "@opencode/cli@${OPENCODE_VERSION}" \
    && npm cache clean --force \
    && mkdir -p /home/opencode
COPY opencode.json /etc/opencode/opencode.json
COPY --chmod=755 hooks/pre-commit /etc/agent-safe/hooks/pre-commit
COPY --chmod=755 opencode-local /usr/local/bin/opencode-local
# The root filesystem is read-only at runtime; update OpenCode by rebuilding.
ENV HOME=/home/opencode
WORKDIR /workspace
ENTRYPOINT ["opencode-local"]
