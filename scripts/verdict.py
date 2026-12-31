"""Draw the "this week's verdict" card: AgentTrial's idea, applied to my own GitHub activity.

Compares the last 7 full days with the 7 before them and writes two SVGs (light and dark).
Standard library only. Needs METRICS_TOKEN, a token with no scopes.
"""

import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from math import comb
from pathlib import Path

USER = "AnshAggr1303"
OUT = Path(__file__).resolve().parent.parent / "assets"
QUERY = """query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) { contributionsCollection(from: $from, to: $to) {
    contributionCalendar { weeks { contributionDays { date contributionCount } } } } } }"""

THEMES = {
    "light": {"bg": "#f6f8fa", "line": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "old": "#8c959f",
              "new": "#0969da", "good": "#1a7f37", "bad": "#cf222e", "warn": "#9a6700"},
    "dark": {"bg": "#151b23", "line": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "old": "#6e7681",
             "new": "#4493f8", "good": "#3fb950", "bad": "#ff7b72", "warn": "#d29922"},
}
STYLE = {  # verdict -> (colour, plain-English line)
    "IMPROVEMENT": ("good", "busier than last week, beyond noise"),
    "REGRESSION": ("bad", "quieter than last week, beyond noise"),
    "NO_CHANGE": ("mut", "about the same as last week"),
    "RUN_MORE": ("warn", "too close to call"),
    "INSUFFICIENT_DATA": ("mut", "not enough activity to judge"),
}


def fetch(token: str, now: datetime) -> dict[str, int]:
    """Contributions per day (YYYY-MM-DD) for the last 15 days."""
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    variables = {"login": USER, "from": (now - timedelta(days=15)).strftime(fmt), "to": now.strftime(fmt)}
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": USER},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise RuntimeError(body["errors"][0]["message"])
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {day["date"]: day["contributionCount"] for week in weeks for day in week["contributionDays"]}


def split_weeks(days: dict[str, int], now: datetime) -> tuple[list[int], list[int]]:
    """(last week, this week), oldest day first. Today is left out because it isn't over."""
    counts = [days.get((now - timedelta(days=ago)).strftime("%Y-%m-%d"), 0) for ago in range(14, 0, -1)]
    return counts[:7], counts[7:]


def decide(old: int, new: int) -> str:
    """If nothing changed, each contribution is a coin flip between the two weeks."""
    total = old + new
    if total < 5:
        return "INSUFFICIENT_DATA"
    tail = sum(comb(total, k) for k in range(max(old, new), total + 1))
    if 2 * tail / 2**total < 0.05:  # exact two-sided binomial test
        return "IMPROVEMENT" if new > old else "REGRESSION"
    return "NO_CHANGE" if total >= 40 else "RUN_MORE"


def draw(old: list[int], new: list[int], verdict: str, c: dict[str, str]) -> str:
    colour, line = STYLE[verdict]
    top = max(*old, *new, 1)
    parts = []
    for x0, label, week, fill in ((28, "last week", old, c["old"]), (238, "this week", new, c["new"])):
        for i, count in enumerate(week):
            height = max(3, round(56 * count / top))
            parts.append(f'<rect x="{x0 + i * 24}" y="{92 - height}" width="18" height="{height}" rx="2" fill="{fill}"/>')
        parts.append(f'<text x="{x0}" y="120" class="n" fill="{c["ink"]}">{sum(week)}</text>')
        parts.append(f'<text x="{x0 + 162}" y="119" class="m" fill="{c["mut"]}" text-anchor="end">{label}</text>')
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 144" role="img">
<title>This week's verdict: {verdict}. {sum(old)} contributions last week, {sum(new)} this week.</title>
<style>text{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif}}
.m{{font-size:15px}}.n{{font-size:20px;font-weight:700}}.v{{font-size:27px;font-weight:700}}</style>
<rect x="1" y="1" width="838" height="142" rx="9" fill="{c["bg"]}" stroke="{c["line"]}" stroke-width="1.5"/>
{"".join(parts)}
<path d="M436 28V116" stroke="{c["line"]}"/>
<text x="466" y="48" class="m" fill="{c["mut"]}">my GitHub contributions, on trial</text>
<text x="466" y="84" class="v" fill="{c[colour]}">{verdict}</text>
<text x="466" y="112" class="m" fill="{c["ink"]}">{line}</text>
</svg>
"""


def main() -> None:
    token = os.environ.get("METRICS_TOKEN")
    if not token:
        sys.exit("METRICS_TOKEN is not set")
    now = datetime.now(timezone.utc)
    old, new = split_weeks(fetch(token, now), now)
    verdict = decide(sum(old), sum(new))
    OUT.mkdir(exist_ok=True)
    for name, colours in THEMES.items():
        (OUT / f"verdict-{name}.svg").write_text(draw(old, new, verdict, colours), encoding="utf-8")
    print(f"{sum(old)} -> {sum(new)}: {verdict}")


if __name__ == "__main__":
    main()
