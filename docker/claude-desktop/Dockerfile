FROM rust:1-bookworm
# Node.js 22 LTS from the official image; Debian bookworm's nodejs package is the end-of-life 18.x.
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-bookworm-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git pkg-config libwebkit2gtk-4.1-dev libappindicator3-dev librsvg2-dev patchelf build-essential ripgrep \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/claude
# The root filesystem is read-only at runtime: update Claude Code and the Rust
# toolchain (including extra targets and components) by rebuilding the image.
ENV HOME=/home/claude CARGO_HOME=/home/claude/.cargo RUSTUP_HOME=/usr/local/rustup DISABLE_AUTOUPDATER=1
WORKDIR /workspace
ENTRYPOINT ["claude"]
