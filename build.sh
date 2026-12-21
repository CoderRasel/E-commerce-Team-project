#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py shell -c "import os; from django.conf import settings; from django.core.files.storage import default_storage; print('=== CLOUD_NAME:', repr(os.environ.get('CLOUDINARY_CLOUD_NAME'))); print('=== STORAGE:', default_storage.__class__)"
python manage.py migrate