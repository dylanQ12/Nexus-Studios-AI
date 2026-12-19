"""Configuración explícita del VPS. Desarrollo sigue usando config.settings."""
import re
from .settings import *

if len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-") or SECRET_KEY.strip()!=SECRET_KEY:
    raise ImproperlyConfigured("Usa una clave aleatoria de producción.")

if DEBUG or os.getenv("DJANGO_DEBUG") != "0":
    raise ImproperlyConfigured("Se requiere DJANGO_DEBUG=0.")
if not os.getenv("DJANGO_ALLOWED_HOSTS") or any(
    not re.fullmatch(r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)*[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?",h) for h in ALLOWED_HOSTS
):
    raise ImproperlyConfigured("Configura dominios explícitos en DJANGO_ALLOWED_HOSTS.")
ALLOWED_HOSTS=[h.strip() for h in ALLOWED_HOSTS]
if not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured("Se requiere PGPASSWORD en el entorno protegido.")
if os.getenv("NEXUS_GOOGLE_ID") and os.getenv("NEXUS_GOOGLE_CALLBACK") not in [
    f"https://{h}/google/retorno/" for h in ALLOWED_HOSTS
]:
    raise ImproperlyConfigured("Verifica el retorno HTTPS de Google.")
if not all(os.getenv(k) for k in ("NEXUS_MEDIA_ROOT","NEXUS_STATIC_ROOT")):
    raise ImproperlyConfigured("Define ambos directorios de archivos.")
MEDIA_ROOT=Path(os.environ["NEXUS_MEDIA_ROOT"])
STATIC_ROOT=Path(os.environ["NEXUS_STATIC_ROOT"])
if (not MEDIA_ROOT.is_absolute() or not STATIC_ROOT.is_absolute()
        or MEDIA_ROOT.resolve().is_relative_to(STATIC_ROOT.resolve())
        or STATIC_ROOT.resolve().is_relative_to(MEDIA_ROOT.resolve())
        or any(path.resolve().is_relative_to(BASE_DIR.resolve()) or BASE_DIR.resolve().is_relative_to(path.resolve()) for path in (STATIC_ROOT, MEDIA_ROOT))):
    raise ImproperlyConfigured("Separa los directorios públicos y privados.")
SESSION_COOKIE_NAME="__Host-nexus"
CSRF_COOKIE_NAME="__Host-nexus-csrf"
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE="Lax"
SECURE_HSTS_SECONDS=int(os.getenv("NEXUS_HSTS_SECONDS","3600"))
SECURE_HSTS_INCLUDE_SUBDOMAINS=os.getenv("NEXUS_HSTS_SUBDOMAINS")=="1"
SECURE_HSTS_PRELOAD=False
SECURE_REFERRER_POLICY="same-origin"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"},
}
