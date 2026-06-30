#!/usr/bin/env bash
# Run the Career-Ops FastAPI backend in development mode.
# Usage: ./run.sh
set -e

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "⚠️  .env not found.  Copying from .env.example — fill in the values before running."
  cp .env.example .env
fi

# Activate a venv if it exists
if [ -f .venv/bin/activate ]; then
  source .venv/bin/activate
elif [ -f .venv/Scripts/activate ]; then
  source .venv/Scripts/activate
fi

uvicorn main:app --reload --host 0.0.0.0 --port 8000
