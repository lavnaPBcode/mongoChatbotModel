"""Authentication endpoints aligned with the MongoDB chat identity.

Chat authorization is always resolved against the MongoDB ``users`` document
referenced by the JWT subject. ``/auth/login/`` is kept as a compatibility
bridge for pre-existing Django users: it authenticates the Django account, maps
it to the matching MongoDB user by email/username, and issues a token signed
with the same ``CHAT_JWT_SECRET`` used by the rest of the API.
"""
import re

from django.contrib.auth import authenticate
from django.urls import path, re_path
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import authorization_service, mongo_service, token_service
from .services.exceptions import AuthError, ChatbotError


def _bearer_token(request):
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.casefold() != "bearer" or not token:
        return ""
    return token


def _find_mongo_user(email=None, username=None):
    clauses = []
    if email:
        clauses.append({"email": {"$regex": "^%s$" % re.escape(email.strip()), "$options": "i"}})
    if username:
        clauses.extend([{"username": username}, {"name": username}])
    if not clauses:
        return None
    db = mongo_service.get_db()
    return db["users"].find_one({"$or": clauses})


def _user_payload(user):
    return {
        "id": str(user["_id"]),
        "name": user.get("name") or user.get("username") or "",
        "email": user.get("email") or "",
        "role": user.get("role") or "",
    }


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username") or request.data.get("email")
        password = request.data.get("password")
        user = authenticate(request, username=username, password=password)
        if not user:
            return Response({"success": False, "error": "Invalid credentials"}, status=401)
        try:
            mongo_user = _find_mongo_user(email=user.email, username=user.username)
            if mongo_user is None:
                return Response(
                    {"success": False, "error": "No chat account is linked to this login."},
                    status=403,
                )
            access = token_service.issue_chat_token(mongo_user, token_type="access")
            refresh = token_service.issue_chat_token(mongo_user, token_type="refresh")
        except ChatbotError as exc:
            return Response({"success": False, "error": exc.message}, status=exc.status_code)
        return Response({
            "success": True,
            "token": access,
            "refresh": refresh,
            "user": _user_payload(mongo_user),
        })


class MeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            claims = token_service.decode_chat_token(_bearer_token(request))
            user_id = token_service.user_id_from_claims(claims)
            scope = authorization_service.resolve_scope(user_id, email=claims.get("email"))
        except ChatbotError as exc:
            return Response({"success": False, "error": exc.message}, status=exc.status_code)
        return Response({
            "success": True,
            "user": {
                "id": scope.user_id,
                "name": scope.user_name or "",
                "email": scope.user_email or "",
                "role": scope.user_role or "",
            },
        })


urlpatterns = [
    path("login/", LoginView.as_view(), name="auth_login_path"),
    path("me/", MeView.as_view(), name="auth_me_path"),
    re_path(r"^login/?$", LoginView.as_view(), name="auth_login"),
    re_path(r"^me/?$", MeView.as_view(), name="auth_me"),
]
