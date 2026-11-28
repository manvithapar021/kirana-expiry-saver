"""WSGI entry point for deployment (Render / any gunicorn host).

Run with:
    gunicorn wsgi:app --bind 0.0.0.0:$PORT
"""
from pathlib import Path

from kirana_expiry.app import app
from kirana_expiry.models import Item, db
from kirana_expiry.seed import seed_data

# Create the instance folder before the app touches the database,
# otherwise a fresh deploy fails with "unable to open database file".
Path(app.instance_path).mkdir(parents=True, exist_ok=True)

with app.app_context():
    db.create_all()
    try:
        seed_data()
    except Exception:
        pass
