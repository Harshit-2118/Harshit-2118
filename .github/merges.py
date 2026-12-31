"""Render the public station board, skyline, signals and community train."""
from collections import Counter
from pathlib import Path
from html import escape
import json
import re
import subprocess
import math

ASSETS = Path("assets/station")
QUERY = """
query($cursor: String) {
  user(login: "Harshit-2118") {
    pullRequests(first: 50, after: $cursor, states: [MERGED]) {
      pageInfo {hasNextPage endCursor}
      nodes { mergedAt title url number repository {nameWithOwner visibility} }
    }
  }
}
"""
TRACK = ["pytorch/pytorch/211719", "opencv/opencv/32138", "lenskit/lkpy/1299"]
TRAINS = ["express", "steam", "freight", "double"]
INK = "#0c1327"
GOLD = "#ffc878"
MINT = "#65f5c6"


def api(*args):
    result = json.loads(subprocess.check_output(["gh", "api", *args]))
    if result.get("errors"):
        raise ValueError("Incomplete GitHub response")
    return result


def public_merges():
    items = {}
    args = ["graphql", "-f", "query=" + QUERY]
    cursor = []
    while True:
        page = api(*args, *cursor)["data"]["user"]["pullRequests"]
        for pr in page["nodes"]:
            if pr and pr.get("repository") and pr["repository"]["visibility"] == "PUBLIC":
                items[pr["url"]] = pr
        info = page["pageInfo"]
        if not info["hasNextPage"]:
            return list(items.values())
        cursor = ["-f", "cursor=" + info["endCursor"]]


def state(track):
    repo, n = track.rsplit("/", 1)
    pr = api(f"repos/{repo}/pulls/{n}")
    return "merged" if pr["merged_at"] else pr["state"]


def winner(reactions):
    scores = [reactions.get(key, 0) for key in ("rocket", "heart", "hooray", "eyes")]
    return TRAINS[scores.index(max(scores))]


def label(x, y, text, size=13, color="#edf3ff"):
    return (f'<text x="{x}" y="{y}" font-family="monospace" font-size="{size}" '
            f'font-weight="bold" fill="{color}">{escape(str(text))}</text>')


def rect(x, y, w, h, color):
    return f'<path fill="{color}" d="M{x} {y}h{w}v{h}h-{w}Z"/>'


def save(name, h, body):
    image = (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{2*h}" '
             f'viewBox="0 0 540 {h}">'+rect(0, 0, 540, h, INK)+body+'</svg>')
    (ASSETS / (name + ".svg")).write_text(image)
    (ASSETS / (name + "-still.svg")).write_text(re.sub(r'<animate[^>]+/>', '', image))


def board(prs):
    s = label(15, 23, "DEPARTURES", 16, GOLD) + label(386, 22, "MERGED  /  UTC", 12, MINT)
    for i, pr in enumerate(prs[:6]):
        y = 34 + 25*i
        repo = pr["repository"]["nameWithOwner"]
        if len(repo) > 33:
            repo = repo[:14] + "…" + repo[-18:]
        s += rect(10, y, 520, 22, "#1a263e") + rect(16, y+8, 6, 6, MINT)
        for x, field, color in [(30, pr["mergedAt"][5:10], GOLD), (104, repo, "#e4ebfb"), (450, "#"+str(pr["number"]), MINT)]:
            s += (f'<g transform="translate({x} {y+11})"><g>'
                  f'<animateTransform attributeName="transform" type="scale" values="1 1;1 .04;1 1;1 1" '
                  f'keyTimes="0;.014;.03;1" begin="{i*.12+x/2000:.3f}s" dur="12s" repeatCount="indefinite"/>'
                  +label(0, 5, field, 13, color)+'</g></g>')
    save("departures", 39 + 25*min(len(prs), 6), s)


def skyline(counts):
    # Each building is one external repository. Larger cities scale to fit.
    n = len(counts)
    side = max(4, math.ceil(n ** .5))
    slots = sorted(((i,j) for i in range(side) for j in range(side)),
                   key=lambda a: ((a[0]-(side-1)/2)**2+(a[1]-(side-1)/2)**2, sum(a)))
    towers = dict(zip(slots, counts.most_common()))
    step = 122 / side
    s = '<g shape-rendering="crispEdges">'
    for i,j in sorted(slots,key=sum):
        x, y = 145+(i-j)*step, 116+(i+j+1-side)*step*.46
        s += f'<g transform="translate({x:.2f} {y:.2f}) scale({step/30:.3f})">'
        s += '<path fill="#132d40" stroke="#22605e" d="M-30 0L0 -14L30 0L0 14Z"/>'
        if (i,j) in towers:
            repo,num = towers[i,j]
            height = round(10+48*math.log1p(num)/math.log1p(max(8,max(counts.values()))))
            s += f'<title>{escape(repo)} · {num}</title>'
            s += f'<path fill="#178379" d="M-19 0v-{height}l19 9v{height}Z"/>'
            s += f'<path fill="#114863" d="M19 0v-{height}l-19 9v{height}Z"/>'
            s += f'<path fill="#74efc9" d="M-19 -{height}l19 -9 19 9 -19 9Z"/>'
            for k in range(5,height-1,7):
                for a in (-14,-7,6,13):
                    if (i+j+k+a)%3:
                        s += rect(a,-k+6-abs(a)//2,3,3,GOLD if a>0 else "#caffde")
            s += f'<g><animate attributeName="opacity" values="1;.3;1" dur="{2+i%3}s" repeatCount="indefinite"/>'
            s += rect(-2,-height-5,4,5,"#fff4ac")+'</g>'
        s += '</g>'
    s += '</g>'+label(290,39,"CONTRIBUTION CITY",16,MINT)
    s += label(290,68,str(sum(counts.values()))+" merged PRs",15)
    s += label(290,89,str(n)+" external repos",15)
    for i,(name,num) in enumerate(counts.most_common(3)):
        s += label(290,126+22*i,name.split("/")[-1][:22],13,"#b6c6e4")
        s += label(481,126+22*i,num,13,GOLD)
    save("skyline",198,s)


def update_credits(text, prs, extra):
    # The portfolio feed omits the two credits already in its static HTML.
    credits = {
        "https://github.com/deepset-ai/haystack/pull/13789": "Haystack",
        "https://github.com/huggingface/sentence-transformers/pull/4514": "Sentence Transformers",
    }
    authored = {p["url"].lower() for p in prs}
    previous = text.split("<!-- breakdown -->")[1].split("<!-- /breakdown -->")[0]
    for url in re.findall(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+", previous):
        credits.setdefault(url, url.split("/")[4])
    for item in extra:
        url = item.get("url", "").lower()
        match = re.fullmatch(r"https://github\.com/([\w.-]+)/([\w.-]+)/pull/\d+", url)
        if (match and match[1] != "harshit-2118" and item.get("role") == "co-author"
                and re.fullmatch("[a-f0-9]{40}", item.get("sha") or "")):
            credits.setdefault(url, match[2])
    links = [f'<a href="{url}">{label}</a>' for url,label in credits.items() if url not in authored]
    fields = {
        "credited": len(authored) + len(links),
        "agent": sum(url.startswith("https://github.com/openagenthq/openagent-eval/pull/") for url in authored),
        "breakdown": f"{len(authored)} authored merges · {len(links)} co-author credits ({', '.join(links)})",
    }
    for key, value in fields.items():
        before, rest = text.split(f"<!-- {key} -->")
        _, after = rest.split(f"<!-- /{key} -->")
        text = f"{before}<!-- {key} -->{value}<!-- /{key} -->{after}"
    return text


def render(prs, states, train, extra=()):
    prs = [pr for pr in prs if not pr["repository"]["nameWithOwner"].lower().startswith("harshit-2118/")]
    prs = sorted(prs,key=lambda p:(p["mergedAt"],p["url"]),reverse=True)
    counts = Counter(p["repository"]["nameWithOwner"] for p in prs)
    if not counts or train not in TRAINS or len(states)!=3:
        raise ValueError("Incomplete profile data")
    recent = {}
    for pr in prs:
        recent.setdefault(pr["repository"]["nameWithOwner"], pr)
    board(list(recent.values()))
    skyline(counts)
    path = Path("README.md")
    text = update_credits(path.read_text(), prs, extra)
    for track, status in zip(TRACK, states):
        assert status in ("merged","open","closed")
        tag = f"<!-- signal {track} -->"
        a,b = text.split(tag)
        rest = b.split("<!-- end signal -->",1)[1]
        text = a+tag+picture(status,status+" PR","92")+"<!-- end signal -->"+rest
    text = re.sub(r'pier-(express|steam|freight|double)\.svg',f'pier-{train}.svg',text)
    a, rest = text.split("<!-- recent-merges:start -->")
    _, b = rest.split("<!-- recent-merges:end -->")
    rows = []
    for pr in prs[:10]:
        name = escape(pr["repository"]["nameWithOwner"])
        title = escape(" ".join(pr["title"].split())).replace("@","&#64;")
        rows.append(f'<li><a href="{escape(pr["url"])}">{name} #{int(pr["number"])}</a> · {title}</li>')
    text = a+"<!-- recent-merges:start -->\n<ul>\n"+"\n".join(rows)+"\n</ul>\n<!-- recent-merges:end -->"+b
    a, rest = text.split("<!-- towers -->")
    _, b = rest.split("<!-- end towers -->")
    rows = [f'<li>{escape(name)} · {num}</li>' for name,num in counts.most_common()]
    path.write_text(a+"<!-- towers -->\n<ul>\n"+"\n".join(rows)+"\n</ul>\n<!-- end towers -->"+b)


def picture(name, alt, width="100%"):
    return ('<picture><source media="(prefers-reduced-motion: reduce)" '
            f'srcset="assets/station/{name}-still.svg"><img width="{width}" '
            f'src="assets/station/{name}.svg" alt="{alt}"></picture>')


if __name__ == "__main__":
    poll = api("repos/Harshit-2118/Harshit-2118/issues/1")
    try:
        feed = api("repos/Harshit-2118/harshit-2118.github.io/contents/activity.json?ref=orbit-data",
                   "-H", "Accept: application/vnd.github.raw+json")
        extra = feed["credits"]
    except (subprocess.CalledProcessError, KeyError, ValueError):
        print("Portfolio feed unavailable, retaining published co-author credits")
        extra = []
    render(public_merges(), [state(t) for t in TRACK], winner(poll["reactions"]), extra)
