"""Refresh only the public merge list in the profile README."""
import html
import json
from pathlib import Path
import subprocess

QUERY = """
query($cursor: String) {
  user(login: "Harshit-2118") {
    pullRequests(first: 50, after: $cursor, states: [MERGED],
                 orderBy: {field: UPDATED_AT, direction: DESC}) {
      pageInfo {hasNextPage endCursor}
      nodes {
        mergedAt updatedAt title url number
        repository {nameWithOwner visibility}
      }
    }
  }
}
"""
START = "<!-- recent-merges:start -->"
END = "<!-- recent-merges:end -->"


def latest():
    results = {}
    cursor = None
    while True:
        args = ["gh", "api", "graphql", "-f", "query=" + QUERY]
        if cursor:
            args += ["-f", "cursor=" + cursor]
        response = json.loads(subprocess.check_output(args))
        if response.get("errors"):
            raise RuntimeError("Incomplete GitHub response")
        page = response["data"]["user"]["pullRequests"]
        for pr in page["nodes"]:
            if pr and pr["repository"] and pr["repository"]["visibility"] == "PUBLIC":
                results[pr["url"]] = pr
        prs = sorted(results.values(), key=lambda x: (x["mergedAt"], x["url"]), reverse=True)
        info = page["pageInfo"]
        # Older pages cannot have a newer merge than their last update.
        if not info["hasNextPage"] or (
            len(prs) >= 10 and page["nodes"][-1]["updatedAt"] < prs[9]["mergedAt"]
        ):
            return prs[:10]
        cursor = info["endCursor"]


def update(text, prs):
    if not prs or text.count(START) != 1 or text.count(END) != 1:
        raise ValueError("Missing merge data or README markers")
    before, rest = text.split(START)
    _, after = rest.split(END)
    groups = {}
    for pr in prs:
        groups.setdefault(pr["repository"]["nameWithOwner"], []).append(pr)
    rows = []
    for name, items in groups.items():
        pr = items[0]
        title = html.escape(" ".join(pr["title"].split())).replace("@", "&#64;")
        links = " · ".join(
            f'<a href="{html.escape(p["url"])}">#{int(p["number"])}</a>' for p in items
        )
        rows.append(f'<li><strong>{html.escape(name)}</strong> · {pr["mergedAt"][:10]}'
                    f'<br>{title}<br>{links}</li>')
    return before + START + "\n<ul>\n" + "\n".join(rows) + "\n</ul>\n" + END + after


if __name__ == "__main__":
    path = Path("README.md")
    path.write_text(update(path.read_text(), latest()))
