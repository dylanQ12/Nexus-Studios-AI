"""Configuración explícita del VPS. Desarrollo sigue usando config.settings."""
from .settings import *

if DEBUG or os.getenv("DJANGO_DEBUG") != "0":
    raise ImproperlyConfigured("Se requiere DJANGO_DEBUG=0.")
if not os.getenv("DJANGO_ALLOWED_HOSTS") or any(
    not h.strip() or "*" in h or h.startswith(".") for h in ALLOWED_HOSTS
):
    raise ImproperlyConfigured("Configura dominios explícitos en DJANGO_ALLOWED_HOSTS.")
ALLOWED_HOSTS=[h.strip() for h in ALLOWED_HOSTS]
if not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured("Se requiere PGPASSWORD en el entorno protegido.")
if os.getenv("NEXUS_GOOGLE_ID") and os.getenv("NEXUS_GOOGLE_CALLBACK") not in [
    f"https://{h}/google/retorno/" for h in ALLOWED_HOSTS
]:
    raise ImproperlyConfigured("Verifica el retorno HTTPS de Google.")
MEDIA_ROOT=Path(os.environ["NEXUS_MEDIA_ROOT"])
STATIC_ROOT=Path(os.environ["NEXUS_STATIC_ROOT"])
if (not MEDIA_ROOT.is_absolute() or not STATIC_ROOT.is_absolute()
        or MEDIA_ROOT.resolve().is_relative_to(STATIC_ROOT.resolve())
        or STATIC_ROOT.resolve().is_relative_to(MEDIA_ROOT.resolve())
        or BASE_DIR.resolve().is_relative_to(STATIC_ROOT.resolve())):
    raise ImproperlyConfigured("Separa los directorios públicos y privados.")
SESSION_COOKIE_NAME="__Host-nexus"
CSRF_COOKIE_NAME="__Host-nexus-csrf"
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE="Lax"
SECURE_HSTS_SECONDS=int(os.getenv("NEXUS_HSTS_SECONDS","3600"))
SECURE_HSTS_INCLUDE_SUBDOMAINS=os.getenv("NEXUS_HSTS_SUBDOMAINS")=="1"
SECURE_HSTS_PRELOAD=False
SECURE_REFERRER_POLICY="same-origin"
