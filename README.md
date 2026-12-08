# Projectify

A Flask API and Celery worker that parses public GitHub repositories with Tree-sitter and stores structural code maps in PostgreSQL.

## Deploy to Render

Create the resources in this repository with Render Blueprint from `render.yaml`, or create them manually.

### Required environment variables

| Variable | Used by | Description |
|---|---|---|
| `DATABASE_URL` | Web + worker | Render PostgreSQL connection string |
| `REDIS_URL` | Web + worker | Render Key Value connection string |
| `OLLAMA_URL` | Web | Reachable Ollama-compatible API base URL |
| `OLLAMA_MODEL` | Web | Model name; defaults to `qwen2.5-coder:1.5b` |

Ollama cannot use `localhost` in the hosted web service. Run it on a reachable host or replace this integration with a hosted model API.

### Web service

- Branch: `main`
- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
- Health check: `/`

### Background worker

- Branch: `main`
- Build: `pip install -r requirements.txt`
- Start: `celery -A worker.celery_app worker --loglevel=info --concurrency=1`

### Database initialization

After the first deploy, open a Render Shell for the web service and run:

```bash
python -c "from app import app; from database import db; app.app_context().push(); db.create_all()"
```

For production schema changes, use an explicit migration tool instead of `db.create_all()`.

## Local development

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

export DATABASE_URL='postgresql://user:password@localhost:5432/projectify'
export REDIS_URL='redis://localhost:6379/0'
export OLLAMA_URL='http://localhost:11434'

python -c "from app import app; from database import db; app.app_context().push(); db.create_all()"
celery -A worker.celery_app worker --loglevel=info
python app.py
```

Send a repository to the API:

```bash
curl -X POST http://127.0.0.1:5001/api/repositories \
  -H 'Content-Type: application/json' \
  -d '{"github_url":"https://github.com/owner/repository"}'
```
