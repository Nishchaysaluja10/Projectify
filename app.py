import os
import requests
import redis
from flask import Flask, request, jsonify
from flask_cors import CORS
from database import db, Repository, ProjectNode

app = Flask(__name__)
CORS(app)

# -------------------------------------------------------------------
# 1. PostgreSQL Configuration
# -------------------------------------------------------------------
database_url = os.environ.get("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL is required")

# Render PostgreSQL URLs can use the legacy postgres:// scheme.
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# -------------------------------------------------------------------
# 2. Redis Cache Configuration
# -------------------------------------------------------------------
redis_url = os.environ.get("REDIS_URL")
if not redis_url:
    raise RuntimeError("REDIS_URL is required")

cache = redis.Redis.from_url(redis_url, decode_responses=True)

# -------------------------------------------------------------------
# API Routes
# -------------------------------------------------------------------

@app.route('/', methods=['GET'])
def health():
    return jsonify({"status": "ok"}), 200

@app.route('/api/repositories', methods=['POST'])
def ingest_repository():
    """Register a GitHub repository and queue its background parser."""
    data = request.get_json(silent=True) or {}
    github_url = data.get('github_url')

    if not github_url:
        return jsonify({"error": "github_url is required"}), 400

    existing_repo = Repository.query.filter_by(github_url=github_url).first()
    if existing_repo:
        from worker import parse_repository_task
        parse_repository_task.delay(existing_repo.id, github_url)
        return jsonify({
            "message": "Repository already exists and queued for parsing",
            "repo_id": existing_repo.id,
        }), 200

    new_repo = Repository(github_url=github_url)
    db.session.add(new_repo)
    db.session.commit()

    from worker import parse_repository_task
    parse_repository_task.delay(new_repo.id, github_url)

    return jsonify({
        "message": "Repository ingested and queued for parsing",
        "repo_id": new_repo.id,
    }), 201

@app.route('/api/repositories/<int:repo_id>/nodes', methods=['GET'])
def get_repository_map(repo_id):
    nodes = ProjectNode.query.filter_by(repository_id=repo_id).all()
    map_data = [{
        "id": node.id,
        "node_name": node.node_name,
        "node_type": node.node_type,
        "edges": node.structural_metadata,
    } for node in nodes]

    return jsonify({"repository_id": repo_id, "nodes": map_data}), 200

@app.route('/api/node-summary/<int:node_id>', methods=['GET'])
def get_node_summary(node_id):
    """Return a cached summary or generate one with an Ollama-compatible API."""
    cache_key = f"node_summary:{node_id}"

    cached_summary = cache.get(cache_key)
    if cached_summary:
        return jsonify({"summary": cached_summary, "source": "redis_cache"}), 200

    node = ProjectNode.query.get_or_404(node_id)
    metadata = node.structural_metadata or {}
    inbound_calls = metadata.get("inbound_calls", [])
    outbound_calls = metadata.get("outbound_calls", [])

    prompt = f"""
    System: You are a codebase teaching assistant. Explain this code block to a student. Output strictly a 2-sentence explanation. No markdown, no introductions.
    Code: {node.code_content}
    This block is CALLED BY: {inbound_calls}
    This block CALLS: {outbound_calls}

    Provide a concise 2-sentence explanation:
    1. What this code block handles internally.
    2. How it bridges its callers to its dependencies.
    """

    ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    try:
        response = requests.post(f'{ollama_url}/api/generate', json={
            "model": os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:1.5b"),
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_ctx": 4096,
                "num_predict": 150,
            },
        }, timeout=int(os.environ.get("OLLAMA_TIMEOUT_SECONDS", "30")))

        response.raise_for_status()
        generated_summary = response.json().get("response", "").strip()
        if not generated_summary:
            return jsonify({"error": "Ollama returned an empty summary"}), 502
    except requests.exceptions.RequestException as exc:
        return jsonify({"error": "Failed to generate summary via Ollama", "details": str(exc)}), 502

    cache.setex(cache_key, 86400, generated_summary)
    return jsonify({"summary": generated_summary, "source": "ollama_generation"}), 200

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', '5001')), debug=False)
