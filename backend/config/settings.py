import os
import sys
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
load_dotenv(ROOT_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-secret-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,marketintel.localhost").split(",")]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "marketdata",
    "news",
    "api",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"

if "test" in sys.argv:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("POSTGRES_DB", "fintrack_market_intel"),
            "USER": os.getenv("POSTGRES_USER", "fintrack_market_intel_user"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", "fintrack_market_intel_password"),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5547"),
        }
    }

AUTH_PASSWORD_VALIDATORS = []
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
}

CORS_ALLOWED_ORIGINS = [
    "http://marketintel-ui.localhost:5179",
    "http://localhost:5179",
    "http://127.0.0.1:5179",
]

FMP_API_KEY = os.getenv("FMP_API_KEY", "")
FMP_BASE_URL = os.getenv("FMP_BASE_URL", "https://financialmodelingprep.com/stable")
ALPHAVANTAGE_API_KEY = os.getenv("ALPHAVANTAGE_API_KEY") or os.getenv("ALPHA_API_KEY", "")
MARKETDATA_PRIMARY_PROVIDER = os.getenv("MARKETDATA_PRIMARY_PROVIDER", "fmp")
MARKETDATA_FALLBACK_PROVIDERS = [p.strip() for p in os.getenv("MARKETDATA_FALLBACK_PROVIDERS", "alphavantage,csv").split(",") if p.strip()]
NEWS_PRIMARY_PROVIDER = os.getenv("NEWS_PRIMARY_PROVIDER", "fmp")
NEWS_FALLBACK_PROVIDERS = [p.strip() for p in os.getenv("NEWS_FALLBACK_PROVIDERS", "").split(",") if p.strip()]
ENABLE_PROVIDER_FALLBACK = os.getenv("ENABLE_PROVIDER_FALLBACK", "True").lower() == "true"
ENABLE_API_CALL_LOGGING = os.getenv("ENABLE_API_CALL_LOGGING", "True").lower() == "true"
MAX_PRICE_REFRESH_SYMBOLS_PER_RUN = int(os.getenv("MAX_PRICE_REFRESH_SYMBOLS_PER_RUN", "25"))
MAX_NEWS_REFRESH_SYMBOLS_PER_RUN = int(os.getenv("MAX_NEWS_REFRESH_SYMBOLS_PER_RUN", "25"))
SP500_CONSTITUENTS_CSV_PATH = os.getenv("SP500_CONSTITUENTS_CSV_PATH", str(ROOT_DIR / "data" / "sp500_constituents.sample.csv"))
