FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl ca-certificates git && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
RUN mkdir -p picobot && touch picobot/__init__.py && \
    uv pip install --system --no-cache . && \
    rm -rf picobot

COPY picobot/ picobot/
RUN uv pip install --system --no-cache .

RUN mkdir -p /root/.picobot

ENTRYPOINT ["picobot"]
CMD ["status"]
