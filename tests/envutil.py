"""Test helper: run code with a controlled process environment (safe inside Hypothesis tests)."""

import os
from contextlib import contextmanager
from unittest import mock

CONFIG_VARS = [
    "APP_ENV",
    "LOG_LEVEL",
    "SUPABASE_URL",
    "SUPABASE_ANON_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SUPABASE_JWT_SECRET",
    "DB_POOL_MIN_SIZE",
    "DB_POOL_MAX_SIZE",
    "DB_CONNECT_TIMEOUT",
    "DB_POOL_TIMEOUT",
    "DB_STATEMENT_TIMEOUT_MS",
    "SUPABASE_AUTH_MODE",
    "SUPABASE_JWT_ALGORITHMS",
    "SUPABASE_JWT_AUDIENCE",
    "SUPABASE_JWT_ISSUER",
    "SUPABASE_JWKS_URL",
    "DATABASE_URL",
    "OPENAI_API_KEY",
    "OPENAI_IMAGE_MODEL",
]

VALID_SUPABASE = {
    "SUPABASE_URL": "https://abcd.supabase.co",
    "SUPABASE_ANON_KEY": "anon-key-0001",
    "SUPABASE_SERVICE_ROLE_KEY": "service-key-0001",
    "DATABASE_URL": "postgresql://user:pw@db.example.com:5432/postgres",
}
VALID_OPENAI = {"OPENAI_API_KEY": "sk-test-0001", "OPENAI_IMAGE_MODEL": "model-x"}


@contextmanager
def env(**values: str):
    """Clear every config variable, then set `values`. Restored on exit."""
    with mock.patch.dict(os.environ, values):
        for name in CONFIG_VARS:
            if name not in values:
                os.environ.pop(name, None)
        yield
