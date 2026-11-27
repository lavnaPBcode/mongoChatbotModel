"""Configurable rate limiting for the expensive, LLM-backed endpoints."""
import time

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle

from .services import token_service
from .services.exceptions import ChatbotError


def _client_identity(request):
    """Return ``(is_authenticated, cache_identity)`` for the caller."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.casefold() == "bearer" and token:
        try:
            claims = token_service.decode_chat_token(token)
            return True, "user:" + token_service.user_id_from_claims(claims)
        except ChatbotError:
            pass
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
    ip = forwarded or request.META.get("REMOTE_ADDR", "") or "unknown"
    return False, "ip:" + ip


class _ChatRateThrottle(SimpleRateThrottle):
    scope = "chat"
    user_setting = ""
    anon_setting = ""

    def __init__(self):
        self.timer = time.time
        self.rate = None
        self.num_requests = None
        self.duration = None
        self.key_ident = None

    def allow_request(self, request, view):
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            return True
        authenticated, ident = _client_identity(request)
        self.key_ident = ident
        self.rate = getattr(settings, self.user_setting if authenticated else self.anon_setting, None)
        if not self.rate:
            return True
        self.num_requests, self.duration = self.parse_rate(self.rate)
        return super().allow_request(request, view)

    def get_cache_key(self, request, view):
        if not self.key_ident:
            return None
        return self.cache_format % {"scope": self.scope, "ident": self.key_ident}


class AskThrottle(_ChatRateThrottle):
    scope = "ask"
    user_setting = "RATE_LIMIT_ASK_USER"
    anon_setting = "RATE_LIMIT_ASK_ANON"


class SearchThrottle(_ChatRateThrottle):
    scope = "search"
    user_setting = "RATE_LIMIT_SEARCH_USER"
    anon_setting = "RATE_LIMIT_SEARCH_ANON"
