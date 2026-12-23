web: sh -c "python manage.py migrate --noinput && python manage.py seed_data && gunicorn config.wsgi:application --workers 3 --bind 0.0.0.0:$PORT --timeout 120"
