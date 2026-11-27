"""Deployment safety checks surfaced by ``manage.py check``."""
from django.conf import settings
from django.core.checks import Warning, register


@register()
def check_persistent_database(app_configs, **kwargs):
    if settings.DEBUG:
        return []
    engine = settings.DATABASES.get("default", {}).get("ENGINE", "")
    if "sqlite3" in engine:
        return [Warning(
            "Production is using SQLite for chat history, sessions and auth users.",
            hint="Set DATABASE_URL to a persistent PostgreSQL database; Render disks are ephemeral.",
            id="rag.W001",
        )]
    return []


@register()
def check_shared_rate_limit_cache(app_configs, **kwargs):
    if settings.DEBUG or not getattr(settings, "RATE_LIMIT_ENABLED", True):
        return []
    backend = settings.CACHES.get("default", {}).get("BACKEND", "")
    if "locmem" in backend.lower():
        return [Warning(
            "Rate limiting is enabled with a per-process LocMemCache.",
            hint="Set CACHE_URL/REDIS_URL so every worker shares the throttle counters.",
            id="rag.W002",
        )]
    return []


@register()
def check_chat_jwt_secret(app_configs, **kwargs):
    if settings.DEBUG or getattr(settings, "CHAT_JWT_SECRET", ""):
        return []
    return [Warning(
        "JWT_SECRET is not configured; account-scoped chat requests will fail.",
        hint="Set JWT_SECRET to the shared HS256 secret used by the token issuer.",
        id="rag.W003",
    )]
