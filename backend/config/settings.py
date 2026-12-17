"""Django settings. Every value has a local default; override with env."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
# The built React app. Docker copies it here; local dev uses Vite instead.
FRONTEND_DIR = Path(
    os.environ.get("FRONTEND_DIR", BASE_DIR.parent / "frontend" / "dist")
)

DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() in {"1", "true"}
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only" if DEBUG else "")
ALLOWED_HOSTS = os.environ.get(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1"
).split(",")

INSTALLED_APPS = ["django.contrib.contenttypes", "rest_framework", "trips"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Nothing is stored: trips get computed and cached in memory.
DATABASES: dict[str, dict[str, str]] = {}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 20_000},
    }
}

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_RATES": {
        "trips": os.environ.get("TRIP_THROTTLE_RATE", "40/min")
    },
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES", "1")),
}

USE_TZ = True
TIME_ZONE = "UTC"
USE_I18N = False
STATIC_URL = "/static/"
WHITENOISE_ROOT = FRONTEND_DIR if FRONTEND_DIR.is_dir() else None
WHITENOISE_INDEX_FILE = True

# External APIs, all free and without keys.
HTTP_USER_AGENT = os.environ.get("HTTP_USER_AGENT", "weather-route/1.0")
OSRM_BASE_URL = os.environ.get(
    "OSRM_BASE_URL", "https://router.project-osrm.org"
)
OSRM_TIMEOUT_SECONDS = 25
NOMINATIM_BASE_URL = os.environ.get(
    "NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org"
)
NOMINATIM_TIMEOUT_SECONDS = 10
OPEN_METEO_BASE_URL = os.environ.get(
    "OPEN_METEO_BASE_URL", "https://api.open-meteo.com"
)
OPEN_METEO_TIMEOUT_SECONDS = 25

PLACES_CSV_PATH = DATA_DIR / "us_places.csv"
SUGGESTIONS_CSV_PATH = DATA_DIR / "place_suggestions.csv"

ROUTE_CACHE_SECONDS = 24 * 3600
WEATHER_CACHE_SECONDS = 30 * 60
# Open-Meteo forecasts 16 days. A week ahead leaves room for the drive
# and the 48 hour heatmap.
MAX_DEPARTURE_DAYS = 7
