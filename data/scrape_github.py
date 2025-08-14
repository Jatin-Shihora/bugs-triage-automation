import os
import time
import json
from github import Github
from dotenv import load_dotenv
from datetime import datetime, timezone

load_dotenv()

token = os.getenv("GITHUB_TOKEN")
if not token:
    raise ValueError("GITHUB_TOKEN not found in .env")

g = Github(token)

repos_list = [
    "facebook/react",
    "vuejs/vue",
    "angular/angular",
    "emberjs/ember.js",
    "jquery/jquery",

    "pytorch/pytorch",
    "tensorflow/tensorflow",
    "tiangolo/fastapi",
    "pallets/flask",
    "django/django",

    "spring-projects/spring-framework",
    "elastic/elasticsearch",
    "apache/kafka",

    "kubernetes/kubernetes",
    "hashicorp/terraform",
    "docker/cli",
    "ansible/ansible",

    "microsoft/vscode",
    "jetbrains/intellij-community",
    "atom/atom",

    "python/cpython",
    "golang/go",
    "rust-lang/rust",
    "apple/swift",

    "flutter/flutter",
    "facebook/react-native",

    "mongodb/mongo",
    "cockroachdb/cockroach",
    "apache/cassandra"
]

def adaptive_sleep():
    rate_limit = g.get_rate_limit().rate
    remaining = rate_limit.remaining
    reset_time = rate_limit.reset.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)

    time_until_reset = (reset_time - now).total_seconds()

    if remaining <= 10:
        wait_seconds = max(time_until_reset, 0) + 5
        print(f"Low quota ({remaining} left). Waiting {int(wait_seconds)}s until reset...")
        time.sleep(wait_seconds)
    else:
        delay = time_until_reset / remaining
        delay = max(delay, 0.3)
        delay = min(delay, 5)  # cap max delay to 5 seconds
        print(f"Sleeping {delay:.2f}s before next API call...")
        time.sleep(delay)

# Ensure directory exists
os.makedirs("data/raw", exist_ok=True)

output_file = "data/raw/issues.jsonl"

# Open the JSONL file once in append mode
with open(output_file, "a", encoding="utf-8") as f:
    for repo_name in repos_list:
        print(f"Scraping: {repo_name}")
        repo = g.get_repo(repo_name)

        try:
            issues = repo.get_issues(state="all", sort="created", direction="desc")
            for i, issue in enumerate(issues):
                if i % 10 == 0 and i > 0:
                    print(f" Processed {i} issues so far in {repo_name}...")

                if issue.pull_request is not None:
                    continue  # skip PRs

                issue_data = {
                    "repo": repo_name,
                    "id": issue.id,
                    "title": issue.title,
                    "body": issue.body,
                    "state": issue.state,
                    "created_at": issue.created_at.isoformat()
                }

                # Write the issue JSON as a single line
                f.write(json.dumps(issue_data, ensure_ascii=False) + "\n")

                adaptive_sleep()

        except Exception as e:
            print(f"!!!!!!Failed to fetch from {repo_name}: {e}")

print(f"Finished scraping. Data saved to {output_file}!!!!!")
