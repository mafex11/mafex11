"""Draw the cards on the profile page: contribution graph, year in numbers, languages.

The graph uses colour steps that fit the person. GitHub colours each day against the busiest days, so a few huge days turn all the
others dark. Here the steps are quartiles of the active days, so each shade covers
about a quarter of them. The counts are GitHub's own and are not changed.

Usage:
  gh api graphql -F query=@scripts/profile.graphql -f login=<login> \
    | python3 scripts/profile_cards.py <out_dir>
"""
import collections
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
CARD_W, CARD_H = 400, 182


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


def frame(width, height, title, theme):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-label="{title}" font-size="12" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif">',
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6" '
        f'fill="{theme["bg"]}" stroke="{theme["border"]}"/>',
        f'<text x="18" y="30" font-size="16" fill="{theme["text"]}">{title}</text>',
    ]


def draw_graph(calendar, theme):
    weeks, total = calendar["weeks"], calendar["totalContributions"]
    steps = quartiles(d["contributionCount"] for w in weeks for d in w["contributionDays"])
    width, height = LEFT + len(weeks) * STEP + 15, TOP + 7 * STEP + 42
    out = frame(width, height, f"{total:,} contributions in the last year", theme)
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


def longest_streak(days):
    best = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        best = max(best, run)
    return best


def draw_numbers(calendar, theme):
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    busiest = max(days, key=lambda d: d["contributionCount"])
    active = sum(1 for d in days if d["contributionCount"])
    weekdays = collections.Counter()
    for day in days:
        weekdays[day["weekday"]] += day["contributionCount"]
    top_weekday = max(weekdays, key=weekdays.get)
    date = dt.date.fromisoformat(busiest["date"])
    tiles = [
        (f"{active}", f"active days out of {len(days)}"),
        (f"{longest_streak(days)} days", "longest streak"),
        (f'{busiest["contributionCount"]:,}', f"on the busiest day, {date.day} {date:%b}"),
        (["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"][top_weekday], "most active weekday"),
    ]
    out = frame(CARD_W, CARD_H, "The last year in numbers", theme)
    for i, (value, label) in enumerate(tiles):
        x, y = 18 + (i % 2) * 192, 76 + (i // 2) * 66
        out.append(f'<text x="{x}" y="{y}" font-size="24" font-weight="600" fill="{theme["text"]}">{value}</text>')
        out.append(f'<text x="{x}" y="{y + 20}" fill="{theme["muted"]}">{label}</text>')
    return "\n".join(out + ["</svg>"])


def draw_languages(repositories, theme):
    """Commits by each public repo's main language.

    Counting bytes would be wrong here: some repos have vendored libraries checked in.
    """
    commits, colors = collections.Counter(), {}
    for entry in repositories:
        language = entry["repository"]["primaryLanguage"]
        if language and not entry["repository"]["isPrivate"]:
            commits[language["name"]] += entry["contributions"]["totalCount"]
            colors[language["name"]] = language["color"] or theme["muted"]
    total = sum(commits.values()) or 1
    out = frame(CARD_W, CARD_H, "Public commits by language", theme)
    for i, (name, count) in enumerate(commits.most_common(5)):
        y, share = 62 + i * 24, count / total
        out.append(f'<text x="18" y="{y}" fill="{theme["text"]}">{name}</text>')
        out.append(f'<rect x="104" y="{y - 9}" width="{max(3, 230 * share):.1f}" height="9" rx="3" fill="{colors[name]}"/>')
        label = f"{share:.0%}" if share >= 0.01 else "&lt;1%"
        out.append(f'<text x="{CARD_W - 18}" y="{y}" text-anchor="end" fill="{theme["muted"]}">{label}</text>')
    return "\n".join(out + ["</svg>"])


def main():
    out_dir = sys.argv[1]
    data = json.load(sys.stdin)["data"]["user"]["contributionsCollection"]
    calendar = data["contributionCalendar"]
    os.makedirs(out_dir, exist_ok=True)
    for name, theme in THEMES.items():
        cards = {
            "contributions": draw_graph(calendar, theme),
            "numbers": draw_numbers(calendar, theme),
            "languages": draw_languages(data["commitContributionsByRepository"], theme),
        }
        for card, svg in cards.items():
            with open(os.path.join(out_dir, f"{card}-{name}.svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    print(f"{calendar['totalContributions']} contributions drawn")


if __name__ == "__main__":
    main()
