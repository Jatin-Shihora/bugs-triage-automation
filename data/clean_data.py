import json
import os
import re

raw_file = "data/raw/issues.jsonl"
clean_file = "data/cleaned/clean_issues.jsonl"

os.makedirs("data/cleaned", exist_ok=True)

def clean_text(text: str) -> str:
    if not text:
        return ""

    # Remove fenced code blocks (``` ... ```)
    text = re.sub(r"```[\s\S]*?```", "", text)

    # Remove inline code (`...`)
    text = re.sub(r"`([^`]*)`", r"\1", text)

    # Remove stack traces (lines starting with spaces or non-word characters)
    text = re.sub(r"(?:^|\n)[ \t]*[a-zA-Z0-9_./#:-]+\([^)]*\).*", "", text)

    # Remove markdown links [text](url)
    text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)

    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", text)

    # Normalize whitespace
    text = re.sub(r"\s+", " ", text)

    return text.strip()

with open(raw_file, "r", encoding="utf-8") as infile, \
     open(clean_file, "w", encoding="utf-8") as outfile:

    for line in infile:
        try:
            issue = json.loads(line)
        except json.JSONDecodeError:
            continue

        title = clean_text(issue.get("title", ""))
        body = clean_text(issue.get("body", ""))

        if not title and not body:
            continue  # skip empty issues

        cleaned_issue = {
            "repo": issue.get("repo", ""),
            "id": issue.get("id"),
            "title": title,
            "body": body,
            "state": issue.get("state", ""),
            "created_at": issue.get("created_at", "")
        }

        outfile.write(json.dumps(cleaned_issue, ensure_ascii=False) + "\n")

print(f"Cleaned data saved to {clean_file}")
