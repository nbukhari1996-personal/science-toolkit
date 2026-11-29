"""Settings for the test suite: the production settings, with a throwaway secret key, plain
http, local hosts and unhashed static files (the hashed storage needs `collectstatic`).
Values already set in the environment win."""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "insecure-key-for-tests-only")
os.environ.setdefault("DJANGO_SECURE_SSL_REDIRECT", "0")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

from sciencekit.settings import *  # noqa: E402,F403
from sciencekit.settings import STORAGES  # noqa: E402

STORAGES = {**STORAGES, "staticfiles": {
    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
STATIC_ROOT = None  # nothing collected in tests; WhiteNoise would warn about a missing directory
