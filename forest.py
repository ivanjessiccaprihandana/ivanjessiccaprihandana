"""Draws the last year of GitHub contributions as a growing forest.

One tile per day, one tree per day with contributions; busier days grow bigger
trees. Usage: GH_TOKEN=... python forest.py <user> <output folder>
"""
import json
import os
import sys
import urllib.request
from datetime import date

QUERY = """query($login: String!) { user(login: $login) { contributionsCollection {
  contributionCalendar { totalContributions weeks { contributionDays {
    date weekday contributionCount contributionLevel } } } } } }"""
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
HEIGHTS = [0, 20, 28, 37, 50]
STEP, SLANT, DEPTH = 14.4, 6, 9  # week spacing, and how each weekday row shifts
LEFT, TOP, WIDTH, HEIGHT = 52, 66, 830, 176

THEMES = {
    "forest": dict(tile="#e4ece5", grass=["", "#c9e6cd", "#b2dcb8", "#9bd1a3", "#84c58e"],
                   leaf=["", "#57b26a", "#3c9d55", "#2b8745", "#1d6f37"], shade="#0b3d1c",
                   trunk="#8a6242", text="#59636e", bird="#59636e"),
    "forest-dark": dict(tile="#161d23", grass=["", "#14301f", "#173a25", "#1a452b", "#1d5132"],
                        leaf=["", "#2f7d46", "#38a055", "#4cc26a", "#74e08d"], shade="#04140a",
                        trunk="#7a5638", text="#8b949e", bird="#8b949e"),
}


def fetch(login):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}", "User-Agent": "contribution-forest"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def tree(level, variant, theme):
    h, leaf, shade = HEIGHTS[level], theme["leaf"][level], theme["shade"]
    w = h * 0.3
    trunk = f'<path d="M-1.2 0V{-h * .3:.1f}H1.2V0Z" fill="{theme["trunk"]}"/>'
    if variant == 0 and level < 4:  # round tree, lit from the left
        r = h * 0.31
        return (f'{trunk}<circle cy="{-h * .62:.1f}" r="{r:.1f}" fill="{leaf}"/>'
                f'<path d="M0 {-h * .62 - r:.1f}a{r:.1f} {r:.1f} 0 0 1 0 {2 * r:.1f}Z" fill="{shade}" opacity=".22"/>')
    full = half = ""
    for base, tip, size in ((.2, .62, 1), (.42, .82, .78), (.62, 1, .55)):  # pine, three layers
        full += f"M{-w * size:.1f} {-h * base:.1f}L0 {-h * tip:.1f}L{w * size:.1f} {-h * base:.1f}Z"
        half += f"M0 {-h * base:.1f}V{-h * tip:.1f}L{w * size:.1f} {-h * base:.1f}Z"
    return f'{trunk}<path d="{full}" fill="{leaf}"/><path d="{half}" fill="{shade}" opacity=".22"/>'


def draw(calendar, theme):
    tiles, trees, months, seen = [], [], [], None
    for week, days in enumerate(w["contributionDays"] for w in calendar["weeks"]):
        first = date.fromisoformat(days[0]["date"])
        if first.month != seen and first.day <= 7:
            months.append(f'<text x="{LEFT + week * STEP - 6 * SLANT:.1f}" y="{TOP + 7 * DEPTH + 18}">{first:%b}</text>')
        seen = first.month
        for day in days:
            row, level = day["weekday"], LEVELS.index(day["contributionLevel"])
            x, y = LEFT + week * STEP - row * SLANT, TOP + row * DEPTH
            fill = theme["grass"][level] if level else theme["tile"]
            tiles.append(f'<path d="M{x:.1f} {y}h12.6l-5 7.6h-12.6Z" fill="{fill}"/>')
            if level:
                shape = tree(level, (week * 5 + row * 3) % 3, theme)
                # Rows further back are drawn first, so near trees overlap them.
                trees.append((row, week, f'<g transform="translate({x + 3.8:.1f} {y + 5})">'
                                         f'<g class="t" style="animation-delay:{week * .07 + row * .05:.2f}s">{shape}</g></g>'))
    bird = '<path d="M-6-2Q-3-5 0 0Q3-5 6-2" fill="none" stroke-width="1.5" stroke-linecap="round"/>'
    flock = "".join(f'<g transform="translate({x} {y}) scale({s})">{bird}</g>' for x, y, s in ((0, 0, 1), (-18, 7, .8), (-15, -8, .7)))
    total = calendar["totalContributions"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{total} contributions in the last year, drawn as a forest">
<style>
text {{ font: 11px -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; fill: {theme["text"]}; }}
.t {{ animation: grow 16s ease-in-out infinite backwards; }}
.b {{ animation: fly 16s linear infinite; }}
@keyframes grow {{
  0% {{ transform: scale(0); }}
  6% {{ transform: scale(1.12); }}
  9%, 88% {{ transform: scale(1); }}
  30%, 60% {{ transform: skewX(-2.5deg); }}
  45%, 75% {{ transform: skewX(2.5deg); }}
  94%, 100% {{ transform: scale(0); }}
}}
@keyframes fly {{ from {{ transform: translate(-30px, 34px); }} 50% {{ transform: translate({WIDTH / 2}px, 16px); }} to {{ transform: translate({WIDTH + 40}px, 30px); }} }}
@media (prefers-reduced-motion: reduce) {{ .t {{ animation: none; }} .b {{ display: none; }} }}
</style>
{"".join(tiles)}
{"".join(shape for _, _, shape in sorted(trees))}
<g class="b" stroke="{theme["bird"]}">{flock}</g>
{"".join(months)}
<text x="{WIDTH - 12}" y="{HEIGHT - 6}" text-anchor="end">{total} contributions in the last year · one tree per active day</text>
</svg>
'''


if __name__ == "__main__":
    user, folder = sys.argv[1:]
    calendar = fetch(user)
    os.makedirs(folder, exist_ok=True)
    for name, theme in THEMES.items():
        with open(os.path.join(folder, f"{name}.svg"), "w", encoding="utf-8") as file:
            file.write(draw(calendar, theme))
    print(f"{calendar['totalContributions']} contributions, {len(calendar['weeks'])} weeks")
