"""Draw the last year of GitHub contributions with colour steps that fit the person.

GitHub colours each day against the busiest days, so a few huge days turn all the
others dark. Here the steps are quartiles of the active days, so each shade covers
about a quarter of them. The counts are GitHub's own and are not changed.

Usage:
  gh api graphql -F query=@scripts/contributions.graphql -f login=<login> \
    | python3 scripts/contribution_graph.py <out_dir>
"""
import datetime as dt
import json
import os
import sys

THEMES = {
    "dark": {"bg": "#0d1117", "border": "#3d444d", "text": "#f0f6fc", "muted": "#9198a1",
             "levels": ["#151b23", "#033a16", "#196c2e", "#2ea043", "#56d364"]},
    "light": {"bg": "#ffffff", "border": "#d1d9e0", "text": "#1f2328", "muted": "#59636e",
              "levels": ["#eff2f5", "#aceebb", "#4ac26b", "#2da44e", "#116329"]},
}
STEP, BOX, LEFT, TOP = 14, 11, 50, 70


def quartiles(counts):
    active = sorted(c for c in counts if c)
    if not active:
        return [1, 2, 3]
    steps = []
    for i in (1, 2, 3):
        cut = active[len(active) * i // 4]
        steps.append(max(cut, steps[-1] + 1) if steps else cut)
    return steps


def level(count, steps):
    return 0 if count == 0 else 1 + sum(count > s for s in steps)


def month_of(week):
    return dt.date.fromisoformat(week["contributionDays"][0]["date"]).strftime("%b")


def draw(calendar, theme):
    weeks, total = calendar["weeks"], calendar["totalContributions"]
    steps = quartiles(d["contributionCount"] for w in weeks for d in w["contributionDays"])
    width, height = LEFT + len(weeks) * STEP + 15, TOP + 7 * STEP + 42
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{total:,} contributions in the last year" font-size="12" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>',
        f'<text x="18" y="30" font-size="16" fill="{theme["text"]}">{total:,} contributions in the last year</text>',
    ]
    for name, row in (("Mon", 1), ("Wed", 3), ("Fri", 5)):
        out.append(f'<text x="18" y="{TOP + row * STEP + 10}" fill="{theme["text"]}">{name}</text>')

    previous = None
    for i, week in enumerate(weeks):
        month = month_of(week)
        # A month that shows for only one week has no room for its label.
        if month != previous and i + 1 < len(weeks) and month_of(weeks[i + 1]) == month:
            out.append(f'<text x="{LEFT + i * STEP}" y="{TOP - 8}" fill="{theme["text"]}">{month}</text>')
        previous = month
        for day in week["contributionDays"]:
            shade = theme["levels"][level(day["contributionCount"], steps)]
            out.append(f'<rect x="{LEFT + i * STEP}" y="{TOP + day["weekday"] * STEP}" '
                       f'width="{BOX}" height="{BOX}" rx="2" fill="{shade}"/>')

    # The legend names the real ranges, because they differ from GitHub's own.
    a, b, c = steps
    ranges = ((1, a), (a + 1, b), (b + 1, c))
    names = ["0"] + [f"{lo}" if lo == hi else f"{lo}–{hi}" for lo, hi in ranges] + [f"{c + 1}+"]
    x, y = LEFT, TOP + 7 * STEP + 14
    out.append(f'<text x="{x}" y="{y + 10}" fill="{theme["muted"]}">Per day</text>')
    x += 56
    for shade, name in zip(theme["levels"], names):
        out.append(f'<rect x="{x}" y="{y}" width="{BOX}" height="{BOX}" rx="2" fill="{shade}"/>')
        out.append(f'<text x="{x + 16}" y="{y + 10}" fill="{theme["muted"]}">{name}</text>')
        x += 32 + 7 * len(name)
    return "\n".join(out + ["</svg>"])


def main():
    out_dir = sys.argv[1]
    user = json.load(sys.stdin)["data"]["user"]
    calendar = user["contributionsCollection"]["contributionCalendar"]
    os.makedirs(out_dir, exist_ok=True)
    for name, theme in THEMES.items():
        with open(os.path.join(out_dir, f"contributions-{name}.svg"), "w", encoding="utf-8") as f:
            f.write(draw(calendar, theme))
    print(f"{calendar['totalContributions']} contributions drawn")


if __name__ == "__main__":
    main()
