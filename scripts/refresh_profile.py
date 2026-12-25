"""Refresh public GitHub profile cards and contribution animation."""
import json
import os
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def api(path, token, payload=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-refresh"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = Request("https://api.github.com" + path, headers=headers,
                      data=json.dumps(payload).encode() if payload is not None else None)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def public_repositories(login, token):
    repos = []
    for page in range(1, 101):
        batch = api(f"/users/{quote(login, safe='')}/repos?per_page=100&page={page}&type=owner", token)
        repos += [item for item in batch if not item.get("private") and item["owner"]["login"] == login]
        if len(batch) < 100:
            return repos
    raise RuntimeError("Repository pagination limit exceeded")


def card(title, body, width=420, height=200):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">'
            f'<title>{escape(title)}</title><rect x="1" y="1" width="{width-2}" height="{height-2}" '
            'rx="16" fill="#142c25" stroke="#427d65"/><g font-family="Arial, sans-serif">'
            f'<text x="20" y="31" font-size="19" font-weight="700" fill="#e8fff1">{escape(title)}</text>'
            f'{body}</g></svg>')


def stat_cards(repos):
    values = [("Public repos", len(repos)), ("Stars", sum(r.get("stargazers_count", 0) for r in repos)),
              ("Forks", sum(r.get("forks_count", 0) for r in repos))]
    stats = "".join(f'<text x="{20+132*i}" y="80" font-size="13" fill="#aad9c3">{label}</text>'
                    f'<text x="{20+132*i}" y="121" font-size="35" fill="#fffaf0" font-weight="700">{n}</text>'
                    for i, (label, n) in enumerate(values))
    stats += f'<text x="20" y="177" fill="#a7c7ba" font-size="12">Public repo metadata · {date.today().isoformat()}</text>'
    counts = Counter(r["language"] for r in repos if r.get("language"))
    rows = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:6]
    scale = max((n for _, n in rows), default=1)
    lang = "".join(f'<text x="20" y="{56+i*21}" font-size="12" fill="#e7f6ee">{escape(label)}</text>'
                   f'<rect x="132" y="{45+i*21}" width="{200*n/scale:.1f}" height="12" rx="5" fill="#66c69d"/>'
                   f'<text x="345" y="{56+i*21}" font-size="12" fill="#e7f6ee">{n}</text>'
                   for i, (label, n) in enumerate(rows))
    lang += '<text x="20" y="184" fill="#a7c7ba" font-size="11">Top primary languages by public repository count</text>'
    return card("GitHub public snapshot", stats), card("Repository primary languages", lang)


def contribution_calendar(login, token):
    query = """query($login: String!) {
      user(login: $login) { contributionsCollection {
        contributionCalendar { totalContributions weeks { contributionDays { date weekday contributionCount } } }
      } }
    }"""
    result = api("/graphql", token, {"query": query, "variables": {"login": login}})
    if result.get("errors"):
        raise RuntimeError("GitHub contribution calendar unavailable to the workflow token")
    return result["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def snake_svg(calendar):
    weeks = calendar["weeks"]
    if not weeks or len(weeks) > 54:
        raise ValueError("Unexpected contribution calendar length")
    palette = ["#223b32", "#245a42", "#2b8056", "#48b47e", "#9ae9b4"]
    step, size, left, top = 15, 11, 24, 64
    cells, centers = [], []
    for i, week in enumerate(weeks):
        days = sorted(week["contributionDays"], key=lambda d: d["weekday"], reverse=bool(i % 2))
        for day in days:
            count = day["contributionCount"]
            level = 0 if count == 0 else 1 if count < 3 else 2 if count < 6 else 3 if count < 10 else 4
            x, y = left + i * step, top + day["weekday"] * step
            cells.append(f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="2" fill="{palette[level]}">'
                         f'<title>{escape(day["date"])}: {count} contributions</title></rect>')
            centers.append((x + size/2, y + size/2))
    if not centers:
        raise ValueError("No calendar days")
    path = "M " + " L ".join(f"{x:g} {y:g}" for x, y in centers)
    # Three moving segments trace the real calendar, not invented contribution cells.
    head = "".join(f'<circle r="{r}" fill="{color}"><animateMotion path="{path}" dur="18s" '
                   f'begin="{delay}s" repeatCount="indefinite"/></circle>'
                   for r, color, delay in [(4, "#f4bd45", 0), (3.6, "#f4bd45", .05), (3.2, "#f4bd45", .1)])
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 198" role="img"><title>Contribution snake</title>'
            '<rect width="900" height="198" rx="16" fill="#142c25"/><g font-family="Arial, sans-serif">'
            '<text x="24" y="32" fill="#e8fff1" font-size="20" font-weight="700">Contribution snake</text>'
            f'<text x="24" y="51" fill="#aad9c3" font-size="12">{calendar["totalContributions"]} contributions visible to the GitHub API</text>'
            + "".join(cells) + head + '<text x="24" y="185" fill="#aad9c3" font-size="12">GitHub contribution calendar · most recent year</text></g></svg>')


def save_svg(path, content):
    ElementTree.fromstring(content)
    path.write_text(content + "\n", encoding="utf-8")


def main():
    login = os.environ.get("PROFILE_LOGIN", "raj222388")
    token = os.environ.get("GH_TOKEN")
    stats, languages = stat_cards(public_repositories(login, token))
    ASSETS.mkdir(exist_ok=True)
    save_svg(ASSETS / "stats.svg", stats)
    save_svg(ASSETS / "languages.svg", languages)
    # A failed API query should leave the last valid calendar untouched.
    calendar = contribution_calendar(login, token)
    save_svg(ASSETS / "contribution-snake.svg", snake_svg(calendar))


if __name__ == "__main__":
    main()
