FROM php:8.3-cli-bookworm
# Node.js 22 LTS from the official image; Debian bookworm's nodejs package is the end-of-life 18.x.
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-bookworm-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git unzip libzip-dev libpq-dev ripgrep \
    && docker-php-ext-install pdo_mysql pdo_pgsql zip \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/claude
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer
# The root filesystem is read-only at runtime; update Claude Code by rebuilding the image.
ENV HOME=/home/claude COMPOSER_HOME=/home/claude/.composer DISABLE_AUTOUPDATER=1
WORKDIR /workspace
ENTRYPOINT ["claude"]
