# ollama-safe agent: the Codex CLI from the chatgpt-safe image, pointed at the
# local model server instead of ChatGPT. No account or sign-in is used.
#   docker build -t ollama-safe-agent docker/ollama-agent
ARG BASE=chatgpt-safe-dev
FROM ${BASE}
COPY --chmod=755 codex-local /usr/local/bin/codex-local
ENTRYPOINT ["codex-local"]
