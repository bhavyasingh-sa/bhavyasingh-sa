import datetime
import json
import os
import re
import subprocess
import sys

USER = os.environ.get("GITHUB_USER", "bhavyasingh-sa")
README = "README.md"
START = "<!-- OPEN_SOURCE:START -->"
END = "<!-- OPEN_SOURCE:END -->"

# Each group is one collapsible section in the README, in this order.
# A PR goes in the first group it matches. Matching is by PR label (compared
# without case or punctuation, so "NSoC'26" and "nsoc26" are the same) or by
# repository, for events that do not label their PRs. "prs" is for a single
# pull request that has no label, written as "owner/repo#number" in lowercase.
EVENTS = [
    {
        "title": "Nexus Spring of Code 2026 (NSoC '26)",
        "labels": {"nsoc26"},
        "repos": set(),
        "prs": {"saisiddi/raktsetu#84", "pratyush-panda-2006/careerforge#6195"},
    },
    {
        "title": "OSDC Winter of Code 2026",
        "labels": {"woc", "woc2026"},
        "repos": {
            "sohamkukreti/urlias",
            "manofdiamond/android-drama-timer",
            "codelif/pyjiit",
        },
        "prs": set(),
    },
]
OTHER_TITLE = "Other contributions"


def fetch_prs():
    out = subprocess.run(
        [
            "gh", "search", "prs",
            "--author", USER,
            "--limit", "100",
            "--json", "repository,number,title,state,url,createdAt,closedAt,labels",
        ],
        check=True, capture_output=True, text=True,
    ).stdout
    prs = json.loads(out)
    own = USER.lower() + "/"
    return [p for p in prs if not p["repository"]["nameWithOwner"].lower().startswith(own)]


def clean_title(title):
    title = re.sub(r"^\w+(\([^)]*\))?!?:\s*", "", title.strip())
    title = re.sub(r"^\[[^\]]*\]\s*", "", title)
    return title[:1].upper() + title[1:] if title else title


def status_label(state):
    if state == "merged":
        return "merged"
    if state == "open":
        return "open, awaiting review"
    return "closed"


def sort_key(pr):
    when = pr["closedAt"] if pr["state"] == "merged" else pr["createdAt"]
    return when or ""


def normalize(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def event_title(pr):
    labels = {normalize(label["name"]) for label in pr.get("labels", [])}
    repo = pr["repository"]["nameWithOwner"].lower()
    pr_id = f"{repo}#{pr['number']}"
    for event in EVENTS:
        if labels & event["labels"] or repo in event["repos"] or pr_id in event["prs"]:
            return event["title"]
    return OTHER_TITLE


def pr_line(pr):
    repo = pr["repository"]["name"]
    return (
        f"- [{repo} #{pr['number']}]({pr['url']}) — "
        f"{clean_title(pr['title'])} ({status_label(pr['state'])})"
    )


def counts(prs):
    merged = sum(1 for p in prs if p["state"] == "merged")
    still_open = sum(1 for p in prs if p["state"] == "open")
    parts = []
    if merged:
        parts.append(f"{merged} merged")
    if still_open:
        parts.append(f"{still_open} open")
    return ", ".join(parts)


def build(prs):
    shown = [p for p in prs if p["state"] in ("merged", "open")]
    shown.sort(key=sort_key, reverse=True)
    shown.sort(key=lambda p: p["state"] != "open")

    order = [event["title"] for event in EVENTS] + [OTHER_TITLE]
    groups = {title: [] for title in order}
    for p in shown:
        groups[event_title(p)].append(p)

    sections = []
    for title in order:
        items = groups[title]
        if not items:
            continue
        # The blank line after </summary> is needed so the list renders as Markdown.
        sections.append(
            "<details>\n"
            f"<summary><b>{title}</b> — {counts(items)}</summary>\n"
            "\n"
            + "\n".join(pr_line(p) for p in items)
            + "\n\n</details>"
        )
    return "\n\n".join(sections)


def main():
    prs = fetch_prs()
    block = build(prs)
    if not block:
        print("No pull requests found, leaving README unchanged.")
        return 0

    with open(README, encoding="utf-8") as f:
        text = f.read()
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        print("Markers not found in README.", file=sys.stderr)
        return 1
    new = pattern.sub(lambda _: f"{START}\n{block}\n{END}", text)
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    new = re.sub(r"(&v=)\d{8}(?=[\"&])", lambda m: m.group(1) + today, new)
    if new != text:
        with open(README, "w", encoding="utf-8") as f:
            f.write(new)
        print("README updated.")
    else:
        print("README already up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
