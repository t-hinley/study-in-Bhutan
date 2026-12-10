#!/usr/bin/env bash
# Update the Study in Bhutan website to the latest code on GitHub.
# Run on the server:  bash /srv/studyinbhutan/deploy/update.sh
set -euo pipefail
cd /srv/studyinbhutan
echo "== Getting the latest code"
git pull --ff-only
echo "== Installing packages"
.venv/bin/pip install -q -r requirements.txt
echo "== Updating the database"
.venv/bin/python manage.py migrate --noinput
echo "== Updating styles and scripts"
.venv/bin/python manage.py collectstatic --noinput -v0
# Nginx serves these files directly, so they must be readable by it (new files can be created private).
chmod -R u=rwX,go=rX /srv/studyinbhutan/staticfiles
chmod 755 /srv /srv/studyinbhutan 2>/dev/null || true
echo "== Checking settings"
.venv/bin/python manage.py check --deploy --fail-level ERROR
echo "== Restarting the website"
sudo systemctl restart studyinbhutan
sleep 2
systemctl is-active --quiet studyinbhutan && echo "Done: website is running." || { echo "Website did not start:"; sudo journalctl -u studyinbhutan -n 30 --no-pager; exit 1; }
