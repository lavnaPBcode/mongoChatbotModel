from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def index(request):
    """API-only root. Returns JSON info for GET, empty 200 for HEAD (UptimeRobot)."""
    if request.method == "HEAD":
        return HttpResponse()
    return JsonResponse({
        "service": "mongo-chatbot",
        "status": "ok",
        "docs": "/api/v1/health/",
    })
