FROM php:8.3-cli-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl git unzip libzip-dev libpq-dev nodejs npm ripgrep \
    && docker-php-ext-install pdo_mysql pdo_pgsql zip \
    && npm install -g @anthropic-ai/claude-code \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/claude
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer
ENV HOME=/home/claude COMPOSER_HOME=/home/claude/.composer
WORKDIR /workspace
ENTRYPOINT ["claude"]
