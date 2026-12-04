
#!/bin/sh
set -e

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py createsuperuser --noinput || true

exec gunicorn EdenParadise.wsgi:application --bind 0.0.0.0:${PORT:-8000}