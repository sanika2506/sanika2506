"""Refresh one set of profile cards with Python 3.10+ and the standard library."""
import json
import os
import sys
from collections import Counter
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree

USER = "sanika2506"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
ACCENT = "#b4a4ff"
WHITE = "#f2f4ff"
MUTED = "#afbbd4"


def query(url, document, token=None):
    headers = {"Content-Type": "application/json", "User-Agent": "sanika2506-profile"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(url, json.dumps({"query": document}).encode(), headers)
    with urlopen(req, timeout=35) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError(result["errors"][0]["message"])
    return result["data"]


def label(x, y, value, size=14, color=WHITE, anchor="start", weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(value))}</text>')


def box(x, y, w, h, color):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="1" fill="{color}"/>'


def card(name, title, content, width=400, height=208):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"
 width="{width}" height="{height}" font-family="Arial, 'Liberation Sans', sans-serif">
<title>{escape(title)}</title>
<rect x=".5" y=".5" width="{width-1}" height="{height-1}" fill="#101729" stroke="#2c3650" rx="10"/>
<path fill="none" stroke="{ACCENT}" stroke-width="2.5" d="M19 19l6 6-6 6m7 0h8"/>
{label(42, 31, title, 17, WHITE, weight=700)}
{content}
</svg>
"""
    ElementTree.fromstring(svg)
    output = ASSETS / f"{name}.svg"
    temp = output.with_suffix(".tmp")
    temp.write_text(svg, encoding="utf-8")
    temp.replace(output)


def contributions(weeks):
    days = [day for week in weeks for day in week["contributionDays"]]
    if len(days) < 365 or not 50 <= len(weeks) <= 54:
        raise ValueError("Incomplete calendar")
    current = longest = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        longest = max(longest, run)
        # Allow the current day to finish before treating it as a gap.
        if day is not days[-1] or run:
            current = run
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    end = date.fromisoformat(days[-1]["date"])
    parts = [label(380, 31, end.strftime("%d %b %Y"), 13, MUTED, "end")]
    for x, n, title in [(20, sum(totals), "contributions"), (170, current, "streak"), (285, longest, "best")]:
        parts.append(label(x, 73, str(n) + ("d" if x != 20 else ""), 27, WHITE, weight=700))
        parts.append(label(x, 92, title, 13, MUTED))
    for i, count in enumerate(totals):
        height = round(56 * count / max(1, max(totals)))
        x = round(20 + i * 355 / (len(totals) - 1))
        parts.append(box(x, 163 - max(height, 2), 5, max(height, 2), ACCENT if count else "#3f4967"))
    parts.append(label(20, 188, "Weekly contributions · past year", 13, MUTED))
    card("github", "GitHub", "".join(parts))


def languages(totals):
    if not totals.total():
        raise ValueError("No public language data")
    items = totals.most_common(5)
    rest = totals.total() - sum(n for _, n in items)
    if rest:
        items.append(("Other", rest))
    colors = ["#b4a4ff", "#7866db", "#80bfff", "#95d9d7", "#d9dff2", "#596888"]
    parts = [label(380, 31, "public code · bytes", 13, MUTED, "end")]
    cumulative = 0
    for i, (name, n) in enumerate(items):
        fraction = n / totals.total()
        start = round(cumulative * 100)
        cumulative += fraction
        for index in range(start, round(cumulative * 100)):
            x, y = divmod(index, 10)
            parts.append(box(20 + x * 14, 177 - y * 14, 12, 12, colors[i]))
        y = 63 + i * 24
        parts.extend([box(179, y - 9, 9, 9, colors[i]),
                      label(197, y, name.replace("Jupyter Notebook", "Notebook")[:14], 13),
                      label(380, y, f"{fraction:.1%}", 13, MUTED, "end")])
    card("languages", "Languages", "".join(parts))


def github():
    token = os.environ["GH_TOKEN"]
    cursor = None
    totals = Counter()
    weeks = None
    while True:
        document = """
        { user(login: "sanika2506") {
            contributionsCollection { contributionCalendar {
              weeks { contributionDays { date contributionCount } }
            } }
            repositories(first: 50, after: CURSOR, privacy: PUBLIC,
                         ownerAffiliations: OWNER, isFork: false) {
              pageInfo { endCursor hasNextPage }
              nodes { languages(first: 100) { edges { size node { name } } } }
            }
        } }""".replace("CURSOR", json.dumps(cursor))
        user = query("https://api.github.com/graphql", document, token)["user"]
        weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
        repos = user["repositories"]
        for repo in repos["nodes"]:
            for edge in repo["languages"]["edges"]:
                totals[edge["node"]["name"]] += edge["size"]
        if not repos["pageInfo"]["hasNextPage"]:
            break
        cursor = repos["pageInfo"]["endCursor"]
    contributions(weeks)
    languages(totals)


def leetcode():
    document = """{matchedUser(username:"sanika2506"){
        username submitStatsGlobal{acSubmissionNum{difficulty count}}
    }}"""
    user = query("https://leetcode.com/graphql/", document)["matchedUser"]
    if user["username"].lower() != USER:
        raise ValueError("LeetCode profile mismatch")
    counts = {row["difficulty"]: row["count"] for row in user["submitStatsGlobal"]["acSubmissionNum"]}
    levels = ["Easy", "Medium", "Hard"]
    if sum(counts[key] for key in levels) != counts["All"] or counts["All"] <= 0:
        raise ValueError("Incomplete solved counts")
    today = datetime.now(timezone.utc).strftime("%d %b %Y")
    parts = [label(380, 31, today, 13, MUTED, "end"),
             label(20, 79, counts["All"], 32, WHITE, weight=700),
             label(20, 100, "solved", 14, MUTED)]
    x = 130
    for i, (level, color) in enumerate(zip(levels, ["#95d9d7", "#80bfff", ACCENT])):
        n = counts[level]
        parts.append(label(130 + i * 90, 99, f"{level} {n}", 13, color))
        length = round(250 * n / counts["All"])
        parts.append(box(x, 58, max(0, length - 1), 12, color))
        x += length
    card("leetcode", "LeetCode", "".join(parts), height=124)


if __name__ == "__main__":
    {"github": github, "leetcode": leetcode}[sys.argv[1]]()
