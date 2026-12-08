import os
import requests

node_id = os.environ.get("NODE_ID")
base_url = os.getenv("PROJECTIFY_API_URL", "http://127.0.0.1:5001")

if not node_id:
    raise SystemExit("Set NODE_ID to a valid project_nodes ID")

url = f"{base_url.rstrip('/')}/api/node-summary/{node_id}"

first = requests.get(url, timeout=60)
print("First request:", first.status_code, first.text)

second = requests.get(url, timeout=60)
print("Second request:", second.status_code, first.text)
