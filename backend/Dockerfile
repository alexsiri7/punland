FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS base

FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

FROM base AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src/ src/
RUN uv sync --frozen --no-dev --no-editable --compile-bytecode

FROM base
WORKDIR /app
COPY --from=build /app/.venv .venv
RUN adduser --disabled-password --gecos '' --uid 1000 appuser
USER appuser
ENV PATH="/app/.venv/bin:$PATH"
ENV PUNLAND_ENV=production
EXPOSE 8000
CMD ["punland-api"]
