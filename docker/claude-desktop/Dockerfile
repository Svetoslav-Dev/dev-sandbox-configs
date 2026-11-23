FROM rust:1-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git nodejs npm pkg-config libwebkit2gtk-4.1-dev libappindicator3-dev librsvg2-dev patchelf build-essential ripgrep \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/claude
ENV HOME=/home/claude CARGO_HOME=/home/claude/.cargo RUSTUP_HOME=/usr/local/rustup
WORKDIR /workspace
ENTRYPOINT ["claude"]
