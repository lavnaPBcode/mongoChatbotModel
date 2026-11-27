"""ASGI entry point for deployments that use an ASGI server."""
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
application = get_asgi_application()

try:
    import boosthis
except ImportError:      # optional telemetry package; Render uses config.wsgi
    boosthis = None

if boosthis is not None:
    boosthis.enable_telemetry(
        invite_key=os.environ.get("BOOSTHIS_PROJECT_KEY")
        or "bksend_adaa998910a3e33023f12c317d83c9cf41e63a1a3d595ab26c33db186f1b84f3",
        endpoint="https://www.boosthis.com/api",
        app_name="chatbot",
    )
    application = boosthis.mount(application, bubble=True)
