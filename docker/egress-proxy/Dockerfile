# Allowlist proxy for ollama-safe agents: forwards requests only to the hosts
# in /etc/tinyproxy/allowlist (package registries and Git hosts by default).
#   docker build -t agent-safe-proxy docker/egress-proxy
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends tinyproxy \
    && rm -rf /var/lib/apt/lists/*
COPY tinyproxy.conf /etc/tinyproxy/tinyproxy.conf
COPY allowlist /etc/tinyproxy/allowlist
USER 65534:65534
ENTRYPOINT ["tinyproxy", "-d", "-c", "/etc/tinyproxy/tinyproxy.conf"]
