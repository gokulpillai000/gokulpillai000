#!/usr/bin/env python3
"""Syncs public GitHub repos, collaborator activity & recent events into README.md."""
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

USERNAME = os.environ.get("GH_USERNAME", "gokulpillai000")
README_PATH = os.environ.get("README_PATH", "README.md")
START_MARK = "<!-- GITHUB-LIVE:START -->"
END_MARK = "<!-- GITHUB-LIVE:END -->"


def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{USERNAME}-readme-sync",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def short_date(iso):
    if not iso:
        return "—"
    return iso[:10]


def event_line(ev):
    repo = ev.get("repo", {}).get("name", "")
    url = f"https://github.com/{repo}"
    etype = ev.get("type", "Activity")
    p = ev.get("payload") or {}
    when = short_date(ev.get("created_at", ""))
    if etype == "PushEvent":
        n = p.get("size") or len(p.get("commits") or []) or 1
        label = f"Pushed {n} commit{'s' if n != 1 else ''}"
    elif etype == "CreateEvent":
        label = f"Created {p.get('ref_type', 'item')}"
    elif etype == "PullRequestEvent":
        label = f"{(p.get('action') or 'Updated').capitalize()} pull request"
    elif etype == "IssuesEvent":
        label = f"{(p.get('action') or 'Updated').capitalize()} issue"
    elif etype == "IssueCommentEvent":
        label = "Commented"
    elif etype == "WatchEvent":
        label = "Starred"
    elif etype == "ForkEvent":
        label = "Forked"
    else:
        label = etype.replace("Event", "")
    return f"| `{when}` | {label} | [{repo}]({url}) |"


def build_section(user, repos, events):
    public_repos = user.get("public_repos", len(repos)) if isinstance(user, dict) else len(repos)
    followers = user.get("followers", 0) if isinstance(user, dict) else 0
    ext = {}
    for ev in events:
        full = ev.get("repo", {}).get("name", "")
        if full and not full.lower().startswith(f"{USERNAME.lower()}/"):
            ext[full] = max(ext.get(full, ""), ev.get("created_at", ""))

    lines = [
        f"> **Auto-synced via GitHub Actions** — Public repos: **`{public_repos}`** · External/collab repos: **`{len(ext)}`** · Followers: **`{followers}`** · *Last synced: `{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}`*",
        "",
        "| Repository | Language | Stars | Last Push | Links |",
        "| --- | --- | :---: | :---: | --- |",
    ]
    for r in repos[:12]:
        name = r["name"]
        url = r["html_url"]
        lang = r.get("language") or "—"
        stars = r.get("stargazers_count", 0)
        pushed = short_date(r.get("pushed_at", ""))
        links = f"[Repo]({url})"
        if r.get("homepage"):
            links += f" · [Live]({r['homepage']})"
        lines.append(f"| **[{name}]({url})** | `{lang}` | {stars} | `{pushed}` | {links} |")

    if ext:
        lines.extend(["", "**Recent public collaborator / external repositories:**", ""])
        for full, last_at in sorted(ext.items(), key=lambda x: x[1], reverse=True)[:8]:
            lines.append(f"- [{full}](https://github.com/{full}) *(last active `{short_date(last_at)}`)*")

    if events:
        lines.extend([
            "",
            "<details>",
            "<summary><strong>Recent public GitHub interactions</strong></summary>",
            "",
            "| Date | Action | Repository |",
            "| :---: | --- | --- |",
        ])
        for ev in events[:10]:
            lines.append(event_line(ev))
        lines.extend(["", "</details>"])

    lines.extend([
        "",
        "*Note: Only **public** repositories and **public** collaborator activity are synced automatically. Private repositories stay private.*",
    ])
    return "\n".join(lines)


def main():
    user = fetch_json(f"https://api.github.com/users/{USERNAME}")
    repos = fetch_json(f"https://api.github.com/users/{USERNAME}/repos?sort=pushed&per_page=100")
    events = fetch_json(f"https://api.github.com/users/{USERNAME}/events/public?per_page=30")
    block = f"{START_MARK}\n{build_section(user, repos, events)}\n{END_MARK}"

    content = open(README_PATH, encoding="utf-8").read()
    pattern = re.compile(rf"{re.escape(START_MARK)}.*?{re.escape(END_MARK)}", re.DOTALL)
    if not pattern.search(content):
        raise SystemExit("Marker block not found in README.md")
    updated = pattern.sub(block, content, count=1)
    if updated != content:
        with open(README_PATH, "w", encoding="utf-8") as f:
            f.write(updated)
        print("README.md updated with live GitHub data.")
    else:
        print("README.md already up to date.")


if __name__ == "__main__":
    main()
