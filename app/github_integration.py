# app/github_integration.py
import os
import jwt
import time
import requests

# Use PyGithub for a higher-level API wrapper
from github import Github

import os
import jwt
import time
import requests

# Use PyGithub for a higher-level API wrapper
from github import Github

# Load the private key from the file
def get_private_key() -> str:
    """Reads the private key from a file."""
    key_path = os.getenv("GITHUB_PRIVATE_KEY_PATH") # e.g., 'private-key.pem'
    if not key_path or not os.path.exists(key_path):
        raise FileNotFoundError(f"Private key file not found at {key_path}")
    with open(key_path, 'r') as f:
        return f.read()

def get_github_app_auth():
    """
    Authenticates as a GitHub App and returns an installation token.
    This token is needed to act on a specific repository.
    """
    app_id = os.getenv("GITHUB_APP_ID")
    private_key_path = os.getenv("GITHUB_PRIVATE_KEY_PATH")
    installation_id = os.getenv("GITHUB_INSTALLATION_ID")

    # 1. Read the private key from the file directly. This is the key change!
    try:
        with open(private_key_path, 'rb') as key_file:
            private_key_pem = key_file.read()
    except FileNotFoundError:
        raise FileNotFoundError(f"Private key file not found at: {private_key_path}")

    # Create a JWT token for app authentication
    payload = {
        "iat": int(time.time()),
        "exp": int(time.time()) + 60 * 10, # Token expires in 10 minutes
        "iss": str(app_id),
    }
    encoded_jwt = jwt.encode(payload, private_key_pem, algorithm="RS256")

    # Use the JWT to get an installation access token
    headers = {
        "Authorization": f"Bearer {encoded_jwt}",
        "Accept": "application/vnd.github.v3+json",
    }
    resp = requests.post(
        f"https://api.github.com/app/installations/{installation_id}/access_tokens",
        headers=headers,
    )
    resp.raise_for_status()
    token = resp.json()["token"]

    return Github(token)

def post_comment_on_issue(repo_full_name: str, issue_number: int, comment_body: str):
    """
    Posts a comment on a GitHub issue using the authenticated bot.
    """
    try:
        g = get_github_app_auth()
        repo = g.get_repo(repo_full_name)
        issue = repo.get_issue(number=issue_number)
        issue.create_comment(comment_body)
        print(f"✅ Successfully commented on issue #{issue_number} in {repo_full_name}")
    except Exception as e:
        print(f"❌ Failed to post comment on issue #{issue_number}: {e}")
        raise

def format_issue_comment(pipeline_result: dict) -> str:
    """
    Formats the pipeline's output into a human-readable GitHub comment.
    """
    severity = pipeline_result.get("severity", "N/A")
    rationale = pipeline_result.get("severity_rationale", "N/A")
    cause = pipeline_result.get("likely_cause", "N/A")
    confidence = pipeline_result.get("cause_confidence", 0.0)
    summary = pipeline_result.get("patch_summary", "N/A")
    patch = pipeline_result.get("patch_code", "No patch code provided.")
    steps = "\n".join([f"- {s}" for s in pipeline_result.get("patch_steps", [])])

    comment = f"""
### 🤖 AI Bug Triage & Suggested Fix

Greetings! I'm an automated bot here to help streamline the triage process. Based on my analysis, here's an initial report on this issue:

#### 🚦 Severity
**{severity}**: {rationale}

#### 🕵️ Likely Cause
**Cause**: {cause}
**Confidence**: {confidence:.0%}
*Reasoning*: {pipeline_result.get("cause_reasoning", "N/A")}

#### 🛠️ Suggested Fix
**Summary**: {summary}
{patch}
**Steps to apply**:
{steps}

---
*Disclaimer: This is an AI-generated suggestion. Please review it carefully before applying. It may contain errors.*
"""
    return comment
