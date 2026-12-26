"""Draw the README banner: a sea whose swell is the last year of GitHub activity.

    curl -fsS https://github.com/users/PhilipChng/contributions -o page.html
    python3 scripts/sea.py page.html assets

Reads the public contribution calendar (what a signed-out visitor sees) and writes
sea-day.svg and sea-night.svg. It uses only the standard library and never touches
the network. Only dates and whole numbers are taken from the page, so nothing on it
can end up in the drawing as text. Lettering comes from glyphs.json as outlines,
because fonts cannot be loaded inside an image on GitHub.
"""
import datetime as dt
import json
import pathlib
import re
import sys

NAME = "Philip Ch\u2019ng"
TAGLINE = "Builder in Malaysia"
GLYPHS = pathlib.Path(__file__).with_name("glyphs.json")

W, H = 1200, 600
BASE = 500  # y of a week with no activity
RISE = 165  # height of the busiest week
HORIZON = 420
END = 1062  # x of the current week

DAY = dict(
    sky=("#ffc53d", "#ffe3a1"), sun="#fff6da", isle=("#f0a04b", "#d9793f"),
    far=("#58b8a4", "#2f9a8d"), sea=("#0f8578", "#07505c"), echo="#0a6a69",
    foam="#fff6da", ink="#3b1d1a", water_ink="#e9fbf3", stars=False,
)
NIGHT = dict(
    sky=("#101c4a", "#2b5c86"), sun="#fbe9b7", isle=("#24507a", "#1a3c63"),
    far=("#23698a", "#174f73"), sea=("#0f5a72", "#072740"), echo="#0b4560",
    foam="#bff0e4", ink="#fff1cf", water_ink="#d5f3ee", stars=True,
)


def weeks(page):
    """[(first day of week, total)] and the last day, or an error if anything looks off."""
    days = {i: dt.date.fromisoformat(d) for d, i in
            re.findall(r'data-date="(\d{4}-\d\d-\d\d)" id="(contribution-day-component-\d+-\d+)"', page)}
    counts = {}
    for cell, tip in re.findall(r'<tool-tip[^>]*for="([\w-]+)"[^>]*>([^<]*)', page):
        if cell in days:
            found = re.fullmatch(r"(No|\d{1,3}(?:,\d{3})*|\d{1,6}) contributions? on [A-Z][a-z]+ \d{1,2}[a-z]{2}\.", tip.strip(), re.ASCII)
            if not found:
                raise ValueError("a day has an unexpected label")
            counts[days[cell]] = 0 if found[1] == "No" else int(found[1].replace(",", ""))
    dates = sorted(counts)
    if len(counts) != len(days) or not 358 <= len(dates) <= 372:
        raise ValueError(f"expected a year of days, found {len(dates)} of {len(days)}")
    if (dates[-1] - dates[0]).days != len(dates) - 1:
        raise ValueError("the days are not consecutive")
    totals = {}
    for day in dates:
        sunday = day - dt.timedelta(days=(day.weekday() + 1) % 7)
        totals[sunday] = totals.get(sunday, 0) + counts[day]
    return sorted(totals.items()), dates[-1]


class Type:
    """Draws text as an SVG path from the stored outlines."""

    def __init__(self, font):
        self.em, self.glyphs = font["unitsPerEm"], font["glyphs"]

    def __call__(self, text, x, y, size, anchor="start"):
        k = size / self.em
        width = sum(self.glyphs[c][0] for c in text) * k
        x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
        path = ""
        for c in text:
            advance, outline = self.glyphs[c]
            for op, *p in outline:
                path += op + " ".join(f"{v * k + x if i % 2 == 0 else y - v * k:.1f}" for i, v in enumerate(p))
            x += advance * k
        return path


def swell(points):
    """Monotone cubic curve: it passes through every week and never overshoots."""
    n = len(points)
    slope = [(points[i + 1][1] - points[i][1]) / (points[i + 1][0] - points[i][0]) for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        a, b = slope[i - 1], slope[i]
        m[i] = 0 if a * b <= 0 else 2 * a * b / (a + b)
    d = f"M{points[0][0]:.1f} {points[0][1]:.1f}"
    for i in range(n - 1):
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        t = (x1 - x0) / 3
        d += f"C{x0 + t:.1f} {y0 + m[i] * t:.1f} {x1 - t:.1f} {y1 - m[i + 1] * t:.1f} {x1:.1f} {y1:.1f}"
    return d


def boat(night):
    sail, stripe = ("#ffe2a6", "#d8452f") if night else ("#fffaf0", "#e23d28")
    lamp = '<circle cx="66" cy="-36" r="30" fill="#ffd15c" opacity=".28"/><circle cx="66" cy="-36" r="7" fill="#ffe9a8"/>' if night else ""
    return f"""
  <path d="M-4 -10L6 -168" stroke="#4a2618" stroke-width="6" stroke-linecap="round"/>
  <path d="M-62 -52L-30 -166L70 -140L44 -30Z" fill="{sail}"/>
  <path d="M-54.8 -77.7L-46 -109L57.4 -84.6L50.5 -56Z" fill="{stripe}"/>
  <path d="M44 -30L70 -140L38 -148.3L8 -37Z" fill="#7a2a1a" opacity=".16"/>
  <path d="M-33 -170L74 -142M-65 -49L47 -27" stroke="#4a2618" stroke-width="5" stroke-linecap="round"/>
  {lamp}
  <path d="M-104 -46C-88 -20 -60 -14 0 -14S82 -20 102 -56C100 -14 78 20 44 24H-46C-80 20 -100 -8 -104 -46Z" fill="#c92f22"/>
  <path d="M-104 -46C-88 -20 -60 -14 0 -14S82 -20 102 -56L101 -42C82 -8 60 -2 0 -2S-86 -8 -102.500 -33Z" fill="#ffd23f"/>
  <path d="M-94 -12C-74 4 -50 8 0 8S74 2 92 -16C82 8 66 22 44 24H-46C-70 21 -86 8 -94 -12Z" fill="#8f1d1b"/>"""


def draw(p, data, last, title, label):
    step = END / (len(data) - 1)
    peak = max(c for _, c in data) or 1
    points = [(i * step, BASE - RISE * c / peak) for i, (_, c) in enumerate(data)]
    top = max(range(len(data)), key=lambda i: data[i][1])
    # Past the current week there is nothing to plot, so the water falls flat.
    line = swell(points + [(END + 46, BASE - 6), (W, BASE)])
    # Deep enough to cover the bottom edge while the tide is still low.
    body = f"{line}V2600H0Z"
    bx, by = points[top]
    # The highest week drifts left as the year moves on: keep its label off the sun and on the page.
    sun = 452 if bx >= 960 else 1060
    note = (bx - 112, "end") if bx >= 420 else (bx + 112, "start")

    months, seen = "", None
    for i, (sunday, _) in enumerate(data):
        if sunday.month != seen and seen is not None and sunday.day <= 7:
            months += month_mark(label, sunday.strftime("%b"), i * step)
        seen = sunday.month

    total = sum(c for _, c in data)
    first = data[0][0]
    caption = f"Each swell is one week on GitHub. {total:,} contributions, {first.day} {first:%b %Y} to {last.day} {last:%b %Y}."
    crest = f"{data[top][1]} in the week of {data[top][0].day} {data[top][0]:%b}"
    alt = f"{NAME}, {TAGLINE.lower()}. A sea whose waves show weekly GitHub contributions up to {last.day} {last:%B %Y}: {total:,} in total. A wooden sailing boat rides the highest wave, {crest}."

    stars = ""
    if p["stars"]:
        spots = [(560, 60), (640, 128), (718, 52), (800, 150), (858, 74), (930, 40), (1010, 66), (1140, 48), (1160, 180), (300, 262), (600, 236), (36, 50), (880, 214)]
        stars = '<g fill="#fff6da">' + "".join(f'<circle cx="{x}" cy="{y}" r="{2 + i % 3 * .8:.1f}"/>' for i, (x, y) in enumerate(spots)) + "</g>"
    glints = "".join(
        f'<path d="M{sun - w} {y}H{sun + w}"/>' for w, y in ((92, 430), (66, 443), (78, 456), (40, 469), (52, 482)))
    drop = (BASE - by) * 0.95

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{alt}">
<title>{alt}</title>
<style>
.tide{{transform-origin:0 {BASE}px;animation:rise 2.6s cubic-bezier(.3,.9,.3,1) both}}
.ride{{animation:ride 2.6s cubic-bezier(.3,.9,.3,1) both}}
.bob{{animation:bob 5s ease-in-out 2.6s infinite alternate}}
.drift{{animation:drift 9s ease-in-out infinite alternate}}
@keyframes rise{{from{{transform:scaleY(.05)}}}}
@keyframes ride{{from{{transform:translateY({drop:.1f}px)}}}}
@keyframes bob{{to{{transform:translateY(5px) rotate(4deg)}}}}
@keyframes drift{{to{{transform:translateX(-40px)}}}}
@media(prefers-reduced-motion:reduce){{.tide,.ride,.bob,.drift{{animation:none}}}}
</style>
<defs>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="{p['sky'][0]}"/><stop offset="1" stop-color="{p['sky'][1]}"/></linearGradient>
<linearGradient id="far" x2="0" y2="1"><stop stop-color="{p['far'][0]}"/><stop offset="1" stop-color="{p['far'][1]}"/></linearGradient>
<linearGradient id="sea" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{BASE - RISE}" y2="{H}"><stop stop-color="{p['sea'][0]}"/><stop offset="1" stop-color="{p['sea'][1]}"/></linearGradient>
<clipPath id="frame"><rect width="{W}" height="{H}" rx="18"/></clipPath>
<clipPath id="above"><path d="M0 0H{W}V{HORIZON}H0Z"/></clipPath>
</defs>
<g clip-path="url(#frame)">
<path fill="url(#sky)" d="M0 0H{W}V{HORIZON}H0Z"/>
{stars}
<circle cx="{sun}" cy="356" r="104" fill="{p['sun']}" clip-path="url(#above)"/>
<path fill="{p['isle'][0]}" d="M640 {HORIZON}C680 402 700 366 742 360S792 390 826 386S888 404 930 {HORIZON}Z"/>
<path fill="{p['isle'][1]}" d="M560 {HORIZON}C596 408 622 384 664 384S730 408 780 {HORIZON}ZM0 {HORIZON}V376C40 372 72 396 104 396S150 410 176 {HORIZON}Z"/>
<path fill="url(#far)" d="M0 {HORIZON}H{W}V{H}H0Z"/>
<g class="drift" stroke="{p['sun']}" stroke-width="5" stroke-linecap="round" opacity=".75">{glints}</g>
<g class="tide">
<path fill="url(#sea)" d="{body}"/>
<path fill="{p['echo']}" opacity=".6" transform="translate(0 34)" d="{body}"/>
<path fill="none" stroke="{p['foam']}" stroke-width="6" stroke-linejoin="round" vector-effect="non-scaling-stroke" d="{line}"/>
</g>
<g class="ride"><g transform="translate({bx:.1f} {by - 8:.1f}) rotate(-6) scale(.8)"><g class="bob">{boat(p['stars'])}</g></g></g>
<path fill="{p['ink']}" d="{title(NAME, 56, 148, 112)}"/>
<path fill="{p['ink']}" d="{label(TAGLINE, 62, 204, 36)}"/>
<path fill="{p['ink']}" d="{label(crest, note[0], by - 24, 25, note[1])}"/>
<g fill="{p['water_ink']}">{months}<path d="{label(caption, 40, 578, 25)}"/></g>
</g>
</svg>
"""


def month_mark(label, text, x):
    return f'<path opacity=".8" d="{label(text, x, 538, 21, "middle")}"/>'


def main(page, out):
    data, last = weeks(pathlib.Path(page).read_text(encoding="utf-8"))
    fonts = json.loads(GLYPHS.read_text(encoding="utf-8"))
    title, label = Type(fonts["title"]), Type(fonts["label"])
    for name, palette in (("day", DAY), ("night", NIGHT)):
        pathlib.Path(out, f"sea-{name}.svg").write_text(draw(palette, data, last, title, label), encoding="utf-8")
    print(f"{sum(c for _, c in data):,} contributions, {len(data)} weeks up to {last}")


if __name__ == "__main__":
    main(*sys.argv[1:])
