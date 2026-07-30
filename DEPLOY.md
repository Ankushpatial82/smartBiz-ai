# SmartBiz AI – Deployment Guide

## Option 1: Render (recommended — free public URL)

### Step 1: Push code to GitHub

```bash
cd smartbiz-ai
git init
git add .
git commit -m "Prepare SmartBiz AI for deployment"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/smartbiz-ai.git
git push -u origin main
```

### Step 2: Deploy on Render

1. Go to [https://render.com](https://render.com) and sign up (free).
2. Click **New +** → **Blueprint**.
3. Connect your GitHub repo and select `smartbiz-ai`.
4. Render reads `render.yaml` and creates the web service automatically.
5. Wait 5–10 minutes for the first build.

Your live URL will be something like:  
`https://smartbiz-ai.onrender.com`

### Step 3: Create admin user (one time)

In Render dashboard → your service → **Shell**:

```bash
python manage.py createsuperuser
```

### Notes for Render free tier

- App may sleep after 15 min idle — first visit takes ~30 sec to wake up.
- SQLite data can reset on redeploy. For a stable demo, recreate sample data or upgrade to PostgreSQL later.

---

## Option 2: PythonAnywhere (best for college demo — data persists)

1. Sign up at [https://www.pythonanywhere.com](https://www.pythonanywhere.com) (free account).
2. Open **Files** tab → upload your project zip (exclude `venv/` and `node_modules/`).
3. Open **Web** tab → **Add a new web app** → Manual config → Python 3.12.
4. Set **Virtualenv** path and install deps:

```bash
mkvirtualenv smartbiz --python=python3.12
pip install -r requirements.txt
```

5. Edit WSGI file to point to your project:

```python
import os
import sys
path = '/home/YOUR_USERNAME/smartbiz-ai'
if path not in sys.path:
    sys.path.append(path)
os.environ['DJANGO_SETTINGS_MODULE'] = 'accounting_project.settings'
os.environ['DEBUG'] = 'False'
os.environ['ALLOWED_HOSTS'] = 'YOUR_USERNAME.pythonanywhere.com'
os.environ['SECRET_KEY'] = 'your-long-random-secret-key'
from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

6. Run in Bash console:

```bash
python manage.py collectstatic --noinput
python manage.py migrate
python manage.py createsuperuser
```

7. Reload web app from the **Web** tab.

Live URL: `https://YOUR_USERNAME.pythonanywhere.com`

---

## Environment variables

| Variable | Local | Production |
|----------|-------|------------|
| `SECRET_KEY` | any string | long random string |
| `DEBUG` | `True` | `False` |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | your domain |
| `CSRF_TRUSTED_ORIGINS` | optional | `https://your-domain.com` |

Copy `.env.example` to `.env` for local development.

---

## Run locally

```bash
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
