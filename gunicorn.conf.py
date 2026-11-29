"""Gunicorn settings (loaded automatically from the working directory)."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"
# Each request waits on a separate, killable process for its computation (tools/worker.py),
# so threads are cheap: a few workers with several threads each.
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", "4"))
# Well above the 5 s computation limit, so a slow computation is stopped by the app (with a
# clear message), never by gunicorn killing the whole worker.
timeout = 30
graceful_timeout = 30
accesslog = "-"  # stdout
errorlog = "-"
