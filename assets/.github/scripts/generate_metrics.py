
import os
import json
import urllib.request
from pathlib import Path
from datetime import datetime, timedelta, timezone
from html import escape

USER = os.environ["GH_USER"]
TOKEN = os.environ["GH_TOKEN"]

BG = "#0D1117"
BORDER = "#39254C"
PURPLE = "#C084FC"
ACCENT = "#A855F7"
LIGHT = "#E9D5FF"
MUTED = "#8B949E"

ASSETS = Path("assets")
ASSETS.mkdir(exist_ok=True)

# =====================================
# GITHUB API
# =====================================

def graphql(query, variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({
            "query": query,
            "variables": variables
        }).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Alice-Profile-Metrics"
        },
        method="POST"
    )

    with urllib.request.urlopen(request) as response:
        result = json.load(response)

    if result.get("errors"):
        raise RuntimeError(result["errors"])

    return result["data"]


now = datetime.now(timezone.utc)
start = now - timedelta(days=29)
year_start = now - timedelta(days=364)

query = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    repositories(
      first: 100,
      privacy: PUBLIC,
      affiliations: OWNER,
      isFork: false
    ) {
      totalCount
      nodes {
        stargazerCount
        primaryLanguage {
          name
        }
      }
      pageInfo {
        hasNextPage
      }
    }

    pullRequests(first: 1) {
      totalCount
    }

    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

data = graphql(query, {
    "login": USER,
    "from": year_start.isoformat(),
    "to": now.isoformat()
})["user"]

collection = data["contributionsCollection"]
calendar = collection["contributionCalendar"]

days = {
    day["date"]: day["contributionCount"]
    for week in calendar["weeks"]
    for day in week["contributionDays"]
}

dates = [
    (start + timedelta(days=i)).date().isoformat()
    for i in range(30)
]

values = [days.get(date, 0) for date in dates]

repositories = data["repositories"]["totalCount"]
nodes = data["repositories"]["nodes"]

stars = sum(repo["stargazerCount"] for repo in nodes)

languages = {
    repo["primaryLanguage"]["name"]
    for repo in nodes
    if repo["primaryLanguage"]
}

commits = collection["totalCommitContributions"]
pull_requests = data["pullRequests"]["totalCount"]

# =====================================
# SVG HELPERS
# =====================================

def svg_start(width, height):
    return f"""
<svg xmlns="http://www.w3.org/2000/svg"
     width="{width}" height="{height}"
     viewBox="0 0 {width} {height}">
  <rect x="1" y="1"
        width="{width - 2}"
        height="{height - 2}"
        rx="12"
        fill="{BG}"
        stroke="{BORDER}"/>
  <g font-family="Segoe UI, Arial, sans-serif">
"""


def text(x, y, value, size=14,
         color=LIGHT, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" '
        f'font-size="{size}" fill="{color}" '
        f'text-anchor="{anchor}">'
        f'{escape(str(value))}</text>'
    )


def save_svg(filename, content):
    (ASSETS / filename).write_text(
        content + "</g></svg>",
        encoding="utf-8"
    )

# =====================================
# ACTIVITY TIMELINE
# =====================================

width = 850
height = 290

svg = svg_start(width, height)

svg += text(30, 35, "Contribution Activity", 21, PURPLE)
svg += text(30, 58, "Last 30 days", 12, MUTED)

svg += text(
    820, 35,
    f"{sum(values)} contributions",
    15, LIGHT, "end"
)

left = 55
right = 820
top = 85
bottom = 235

maximum = max(4, max(values))
maximum = ((maximum + 3) // 4) * 4

for i in range(5):
    y = bottom - (bottom - top) * i / 4
    label = maximum * i // 4

    svg += (
        f'<line x1="{left}" y1="{y}" '
        f'x2="{right}" y2="{y}" '
        f'stroke="{BORDER}" '
        f'stroke-dasharray="4 5"/>'
    )

    svg += text(40, y + 4, label, 11, MUTED, "end")

points = []

for i, value in enumerate(values):
    x = left + (right - left) * i / 29
    y = bottom - (bottom - top) * value / maximum
    points.append((x, y))

line = " ".join(
    f"{x:.2f},{y:.2f}" for x, y in points
)

area = f"{left},{bottom} {line} {right},{bottom}"

svg += f"""
<defs>
  <linearGradient id="activityGradient"
                  x1="0" y1="0" x2="0" y2="1">
    <stop offset="0%" stop-color="{ACCENT}"
          stop-opacity="0.45"/>
    <stop offset="100%" stop-color="{ACCENT}"
          stop-opacity="0.02"/>
  </linearGradient>
</defs>

<polygon points="{area}"
         fill="url(#activityGradient)"/>

<polyline points="{line}"
          fill="none"
          stroke="{PURPLE}"
          stroke-width="2.5"
          stroke-linejoin="round"
          stroke-linecap="round"/>
"""

for x, y in points:
    svg += (
        f'<circle cx="{x}" cy="{y}" r="3" '
        f'fill="{LIGHT}"/>'
    )

for i in [0, 7, 14, 21, 29]:
    x = points[i][0]
    label = dates[i][5:].replace("-", "/")
    svg += text(x, 260, label, 11, MUTED, "middle")

save_svg("activity.svg", svg)

# =====================================
# CUSTOM ACHIEVEMENTS
# =====================================

achievements = [
    (
        "First Commit",
        "1 commit in the last year",
        commits >= 1,
        "commit"
    ),
    (
        "Repository",
        "1 public repository",
        repositories >= 1,
        "repo"
    ),
    (
        "Consistency",
        "7 active days this month",
        sum(v > 0 for v in values) >= 7,
        "flame"
    ),
    (
        "Star Collector",
        "1 repository star",
        stars >= 1,
        "star"
    ),
    (
        "Pull Request",
        "1 pull request",
        pull_requests >= 1,
        "pull"
    ),
    (
        "Code Explorer",
        "3 primary languages",
        len(languages) >= 3,
        "code"
    )
]

icons = {
    "commit": (
        '<path d="M-20 0 H-9 M9 0 H20"/>'
        '<circle r="9"/>'
    ),
    "repo": (
        '<rect x="-12" y="-15" width="24" '
        'height="30" rx="3"/>'
        '<path d="M-6 -8 H6 M-6 -1 H6"/>'
    ),
    "flame": (
        '<path d="M0 -19 C20 -4 16 16 0 18 '
        'C-18 16 -20 0 -7 -11 L-5 0 Z"/>'
    ),
    "star": (
        '<path d="M0 -19 L6 -6 L20 -5 '
        'L9 5 L12 19 L0 12 L-12 19 '
        'L-9 5 L-20 -5 L-6 -6 Z"/>'
    ),
    "pull": (
        '<circle cx="-9" cy="-13" r="4"/>'
        '<circle cx="-9" cy="13" r="4"/>'
        '<circle cx="11" cy="13" r="4"/>'
        '<path d="M-9 -9 V9 M11 9 V-7 '
        'L4 -14 M4 -14 H13"/>'
    ),
    "code": (
        '<path d="M-8 -12 L-20 0 L-8 12 '
        'M8 -12 L20 0 L8 12 '
        'M4 -17 L-4 17"/>'
    )
}

svg = svg_start(850, 450)

unlocked = sum(item[2] for item in achievements)

svg += text(30, 35, "Developer Achievements", 21, PURPLE)

svg += text(
    820, 35,
    f"{unlocked}/6 unlocked",
    14, LIGHT, "end"
)

svg += text(
    30, 58,
    "Personal milestones on my coding journey",
    12, MUTED
)

for i, (name, description, active, icon) in enumerate(achievements):

    col = i % 3
    row = i // 3

    x = 25 + col * 270
    y = 80 + row * 175

    cx = x + 130
    cy = y + 48

    color = PURPLE if active else "#484052"
    fill = "#32174D" if active else "#161B22"

    svg += f"""
    <rect x="{x}" y="{y}"
          width="260" height="160"
          rx="10"
          fill="#10141C"
          stroke="{BORDER}"/>

    <g transform="translate({cx},{cy})">

      <path d="M0 -36 L31 -18 L31 18
               L0 36 L-31 18 L-31 -18 Z"
            fill="{fill}"
            stroke="{color}"
            stroke-width="1.5"/>

      <path d="M0 -29 L25 -14 L25 14
               L0 29 L-25 14 L-25 -14 Z"
            fill="none"
            stroke="{color}"
            opacity="0.45"/>

      <g fill="none"
         stroke="{LIGHT if active else color}"
         stroke-width="2.3"
         stroke-linecap="round"
         stroke-linejoin="round">
        {icons[icon]}
      </g>

    </g>
    """

    svg += text(
        cx, y + 100, name, 15,
        PURPLE if active else MUTED,
        "middle"
    )

    svg += text(
        cx, y + 120, description,
        11, MUTED, "middle"
    )

    svg += text(
        cx, y + 143,
        "UNLOCKED" if active else "LOCKED",
        10,
        LIGHT if active else MUTED,
        "middle"
    )

save_svg("achievements.svg", svg)

print("Activity SVG generated successfully.")
print("Achievements SVG generated successfully.")
