#!/bin/bash
# Run on PythonAnywhere Bash (replace YOURUSERNAME if paths differ).
set -e
cd ~/pro_keeper
workon prokeeper
git pull origin main
pip install -r requirements-pythonanywhere.txt
python manage.py migrate
python manage.py collectstatic --no-input
echo "Done. Reload the web app from the PythonAnywhere Web tab."