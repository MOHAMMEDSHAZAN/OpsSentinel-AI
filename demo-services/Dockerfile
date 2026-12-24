# Minimal container for the OpsSentinel AI local demonstration microservices mesh
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system demomesh \
    && useradd --system --gid demomesh --create-home --shell /usr/sbin/nologin demomesh

WORKDIR /app

RUN pip install --no-cache-dir "fastapi>=0.115.0,<1.0.0" "uvicorn[standard]>=0.32.0,<1.0.0"
COPY app.py ./

RUN chown -R demomesh:demomesh /app

USER demomesh

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8001/health || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8001"]
