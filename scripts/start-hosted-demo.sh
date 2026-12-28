#!/bin/sh
set -eu
# Ephemeral secret on each cold start unless supplied in the hosting environment.
if [ -z "${SECRET_KEY:-}" ]; then
    SECRET_KEY=$(python -c 'import secrets; print(secrets.token_urlsafe(48))')
    export SECRET_KEY
fi
python -m alembic upgrade head
exec python -m uvicorn app.hosted_demo:app --host 0.0.0.0 --port "${PORT:-10000}"
