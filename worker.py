import os
import subprocess
import tempfile
from celery import Celery
from dotenv import load_dotenv

from analyzer import process_repository_to_db
from database import db, Repository
from app import app as flask_app

load_dotenv()

redis_url = os.environ.get("REDIS_URL")
if not redis_url:
    raise RuntimeError("REDIS_URL is required")

celery_app = Celery(
    'tasks',
    broker=redis_url,
    backend=os.environ.get("CELERY_RESULT_BACKEND", redis_url),
)
celery_app.conf.update(
    task_track_started=True,
    broker_connection_retry_on_startup=True,
    task_serializer="json",
    accept_content=["json"],
)

@celery_app.task(name="worker.parse_repository_task")
def parse_repository_task(repo_id, repo_url):
    """Clone and map a repository using Tree-sitter."""
    print(f"[Worker] Received job to map Repo ID {repo_id}: {repo_url}")

    with flask_app.app_context():
        repo = Repository.query.get(repo_id)
        if not repo:
            print(f"[Worker] Repo ID {repo_id} not found in DB.")
            return "Failed: Repository not found"

        with tempfile.TemporaryDirectory() as temp_dir:
            try:
                subprocess.run(
                    ["git", "clone", "--depth", "1", repo_url, temp_dir],
                    check=True,
                    capture_output=True,
                    text=True,
                )

                process_repository_to_db(repo_id, temp_dir)
                repo.status = 'parsed'
                db.session.commit()
                print("[Worker] Repository completely mapped.")
                return f"Success for {repo_url}"
            except Exception as exc:
                print(f"[Worker] Pipeline failed: {exc}")
                repo.status = 'failed_parsing'
                db.session.commit()
                return "Failed"
