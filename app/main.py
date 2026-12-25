import os
import logging
import hmac
import hashlib
from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv(override=True)

from langgraph_pipeline.pipeline import run_pipeline
from app.github_integration import post_comment_on_issue, format_issue_comment

logger = logging.getLogger(__name__)

app = FastAPI()

# Pydantic model for webhook payload validation
class IssuePayload(BaseModel):
    action: str
    issue: dict
    repository: dict

@app.get("/")
def read_root():
    return {"message": "AI Bug Triage Bot is running!"}

@app.post("/github/webhook")
async def handle_github_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Endpoint to receive GitHub webhook events.
    """
    # 1. Verify the webhook signature
    signature = request.headers.get("X-Hub-Signature-256")
    if not signature:
        raise HTTPException(status_code=403, detail="Signature missing.")

    body = await request.body()
    secret = os.getenv("GITHUB_WEBHOOK_SECRET").encode()

    hash_object = hmac.new(secret, msg=body, digestmod=hashlib.sha256)
    expected_signature = "sha256=" + hash_object.hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(status_code=403, detail="Invalid signature.")

    # 2. Parse the payload
    payload = await request.json()
    action = payload.get("action")

    # 3. Process only "issues.opened" events
    if action == "opened":
        issue = payload["issue"]
        repo = payload["repository"]

        issue_report = f"Title: {issue['title']}\nBody: {issue['body']}"
        repo_full_name = repo["full_name"]
        issue_number = issue["number"]

        # Use bg tasks to avoid blocakage
        background_tasks.add_task(
            process_issue_and_comment,
            issue_report,
            repo_full_name,
            issue_number
        )
        return {"message": "Webhook received and processing started."}

    return {"message": f"Ignoring event type: {action}"}

# Background task to process the issue and post a comment
def process_issue_and_comment(issue_report: str, repo_full_name: str, issue_number: int):
    try:
        result = run_pipeline(issue_report)
        comment_body = format_issue_comment(result)
        post_comment_on_issue(repo_full_name, issue_number, comment_body)

    except Exception as e:
        logger.exception("Error processing issue %s#%s", repo_full_name, issue_number)
        try:
            post_comment_on_issue(
                repo_full_name,
                issue_number,
                "Sorry, the automated triage bot hit an error while analysing this issue.",
            )
        except Exception:
            logger.exception("Failed to post fallback comment on %s#%s", repo_full_name, issue_number)
