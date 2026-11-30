# ollama-safe agent: Aider (open source, Apache-2.0), talking only to the local
# Ollama server. No OpenAI or Anthropic software, no account.
#   docker build -t ollama-safe-agent docker/ollama-agent
FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git ripgrep \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir aider-chat \
    && mkdir -p /home/aider
COPY --chmod=755 aider-local /usr/local/bin/aider-local
# The root filesystem is read-only at runtime; update Aider by rebuilding the image.
ENV HOME=/home/aider PIP_NO_CACHE_DIR=1
WORKDIR /workspace
ENTRYPOINT ["aider-local"]
