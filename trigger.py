import os
import requests
import sys
from dotenv import load_dotenv

load_dotenv()

github_url = os.getenv("GITHUB_URL")
if not github_url:
    print("Error: GITHUB_URL is not set.")
    sys.exit(1)

api_url = os.getenv("PROJECTIFY_API_URL", "http://127.0.0.1:5001")

try:
    response = requests.post(
        f"{api_url.rstrip('/')}/api/repositories",
        json={"github_url": github_url},
        timeout=30,
    )
    response.raise_for_status()
    print("Success!")
    print(response.json())
except requests.exceptions.RequestException as exc:
    print(f"Failed to trigger API: {exc}")
    sys.exit(1)
