import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PRODUCTION = os.getenv("DJANGO_SETTINGS_MODULE") == "config.production"
if not PRODUCTION:
    load_dotenv(BASE_DIR / ".env", interpolate=False)
if not PRODUCTION and os.getenv("LOCALAPPDATA"):
    load_dotenv(Path(os.environ["LOCALAPPDATA"]) / "NexusStudios" / "google.env", interpolate=False)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Configura DJANGO_SECRET_KEY con al menos 50 caracteres.")
DEBUG = os.getenv("DJANGO_DEBUG") == "1"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")]
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.getenv("PGDATABASE", "nexus_ai"),
    "USER": os.getenv("PGUSER", "nexus_app"),
    "PASSWORD": os.getenv("PGPASSWORD", ""),
    "HOST": os.getenv("PGHOST", "127.0.0.1"),
    "PORT": os.getenv("PGPORT", "5432"),
    "OPTIONS": {"connect_timeout": 5},
}}
AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "account"
LOGOUT_REDIRECT_URL = "login"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else 3600
SESSION_COOKIE_AGE = 43200
LANGUAGE_CODE = "es-ec"
TIME_ZONE = "America/Guayaquil"
USE_I18N = USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ASGI_APPLICATION = "config.asgi.application"

INSTALLED_APPS = [
    'apps.safety',
    'apps.integrations',
    'apps.billing',
    'apps.ai', 'apps.chats', 'apps.knowledge',
    'apps.accounts', 'apps.core', 'apps.portal', 'apps.dashboard', 'apps.public_site', 'apps.services', 'apps.portfolio',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'apps.safety.middleware.Guard',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'


AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


NEXUS_WHATSAPP = os.getenv("NEXUS_WHATSAPP", "")
MEDIA_ROOT = BASE_DIR / "media"
if not PRODUCTION and os.getenv("NEXUS_LOCAL_MEDIA_ROOT"):
    external=Path(os.environ["NEXUS_LOCAL_MEDIA_ROOT"])
    if not external.is_absolute() or external.resolve().is_relative_to(BASE_DIR.resolve()) or not external.is_dir():
        raise ImproperlyConfigured("NEXUS_LOCAL_MEDIA_ROOT debe ser una carpeta privada existente y externa al proyecto.")
    MEDIA_ROOT=external.resolve()

# Keep the optional OpenRouter key outside the project and OneDrive.
NEXUS_ROUTER_FILE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".config") / "NexusStudios" / "openrouter.env"
if not PRODUCTION and NEXUS_ROUTER_FILE.is_file() and not os.environ.get("OPENROUTER_API_KEY"):
    from dotenv import dotenv_values
    os.environ["OPENROUTER_API_KEY"] = dotenv_values(NEXUS_ROUTER_FILE, interpolate=False).get("OPENROUTER_API_KEY") or ""

# Public demonstration videos only. Never expose MEDIA_ROOT to this origin.
from urllib.parse import urlsplit
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError


def video_base(raw):
    value = raw.strip().rstrip("/")
    if not value:
        return ""
    try:
        URLValidator(schemes=["https"])(value)
        url = urlsplit(value)
        if (url.username is not None or url.query or url.fragment or
                any(c in value for c in (" ", ";", chr(39), chr(92), chr(34), "?", "#")) or url.port == 0):
            raise ValueError
    except (ValidationError, ValueError):
        raise ImproperlyConfigured("MEDIA_CDN_URL requiere una base HTTPS sin credenciales ni parámetros.") from None
    return value


MEDIA_CDN_URL = video_base(os.getenv("MEDIA_CDN_URL",""))
