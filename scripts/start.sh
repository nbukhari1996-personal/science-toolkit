#!/bin/sh
# Production start: prepare the database and static files, then serve with gunicorn.
set -e
python manage.py migrate --noinput
python manage.py collectstatic --noinput
exec gunicorn sciencekit.wsgi:application
