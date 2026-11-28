ARG NODE_VERSION=22
FROM node:${NODE_VERSION}-bookworm AS node
FROM python:3.12-slim-bookworm AS python
FROM rust:1-bookworm AS rust
FROM composer:2 AS composer

FROM php:8.3-cli-bookworm AS development

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential ca-certificates curl git unzip zip ripgrep \
        libicu-dev libonig-dev libpq-dev libzip-dev \
        mariadb-client postgresql-client redis-tools sqlite3 \
        libbz2-1.0 libffi8 libgdbm6 libgdbm-compat4 liblzma5 libncursesw6 \
        libreadline8 libsqlite3-0 libssl3 libuuid1 zlib1g \
        pkg-config libwebkit2gtk-4.1-dev libxdo-dev libappindicator3-dev librsvg2-dev patchelf \
    && docker-php-ext-install bcmath intl pdo_mysql pdo_pgsql zip \
    && rm -rf /var/lib/apt/lists/*

COPY --from=python /usr/local/ /usr/local/
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/ /usr/local/lib/node_modules/
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx
COPY --from=rust /usr/local/cargo/bin/ /usr/local/bin/
COPY --from=rust /usr/local/rustup/ /usr/local/rustup/
COPY --from=composer /usr/bin/composer /usr/local/bin/composer

ENV RUSTUP_HOME=/usr/local/rustup
WORKDIR /workspace

RUN php -m | grep -Fx mbstring \
    && node --version && npm --version \
    && python3 -c "import bz2, ctypes, lzma, readline, sqlite3, ssl" \
    && python3 -m venv /tmp/python-check && /tmp/python-check/bin/pip --version \
    && rm -rf /tmp/python-check \
    && rustc --version && cargo --version

FROM development AS codex
RUN npm install -g @openai/codex \
    && mkdir -p /home/codex/.codex
ENV HOME=/home/codex CODEX_HOME=/home/codex/.codex
ENTRYPOINT ["codex"]

FROM development AS claude
RUN npm install -g @anthropic-ai/claude-code \
    && mkdir -p /home/claude
ENV HOME=/home/claude COMPOSER_HOME=/home/claude/.composer
ENTRYPOINT ["claude"]
