#!/usr/bin/env python3
"""Fetch the last year's contribution calendar through the GitHub GraphQL API and
write assets/activity-dark.svg and assets/activity-light.svg.

Env: GITHUB_TOKEN (required), LOGIN (defaults to GITHUB_REPOSITORY_OWNER).
Usage: python3 .github/scripts/activity.py [output-dir]
"""
import datetime as dt
import json
import os
import sys
import urllib.request

QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
  }
}"""

THEMES = {
    "dark": dict(panel="#11161d", line="#2b333d", ink="#e6edf3", mute="#9198a1", dim="#6e7681",
                 teal="#2dd4bf", levels=["#1a2029", "#0e4441", "#146d64", "#1fa898", "#2dd4bf"]),
    "light": dict(panel="#f6f8fa", line="#d1d9e0", ink="#1f2328", mute="#59636e", dim="#6e7781",
                  teal="#0b7f71", levels=["#e4e8ed", "#b3e5dc", "#6ccdbd", "#1fa08e", "#0b7f71"]),
}
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def fetch(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": "bearer " + token, "Content-Type": "application/json",
        "User-Agent": "profile-activity-heatmap"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    user = (data.get("data") or {}).get("user")
    if data.get("errors") or not user:
        sys.exit("GraphQL request failed: %s" % data.get("errors"))
    return user["contributionsCollection"]["contributionCalendar"]


def render(cal, c):
    W, H = 900, 214
    x0, y0, step, cell = 64, 74, 15, 11
    weeks = cal["weeks"]
    total = cal["totalContributions"]
    css = ["text{font-family:%s}.m{font-family:%s}" % (SANS, MONO)]
    css += [".l%d{fill:%s}" % (i, col) for i, col in enumerate(c["levels"])]
    css.append("@keyframes in{from{opacity:0;transform:translateY(3px)}to{opacity:1;transform:translateY(0)}}")
    css.append(".td{animation:td 2.8s ease-in-out infinite}@keyframes td{0%,100%{opacity:.25}50%{opacity:1}}")
    b = ['<rect x=".5" y=".5" width="%d" height="%d" rx="10" fill="%s" stroke="%s"/>' % (W - 1, H - 1, c["panel"], c["line"]),
         '<text x="28" y="42"><tspan font-size="22" font-weight="700" fill="%s">%s</tspan>'
         '<tspan font-size="14" fill="%s"> contributions in the last year</tspan></text>' % (c["teal"], "{:,}".format(total), c["mute"])]
    # month labels
    last_label, prev_month = -9, None
    for i, wk in enumerate(weeks):
        month = int(wk["contributionDays"][0]["date"][5:7])
        if month != prev_month and i - last_label >= 3 and (i > 0 or wk["contributionDays"][0]["date"][8:] <= "07"):
            if i > 0 or len(wk["contributionDays"]) == 7:
                b.append('<text class="m" x="%d" y="%d" font-size="10" fill="%s">%s</text>' % (x0 + i * step, y0 - 9, c["dim"], MONTHS[month - 1]))
                last_label = i
        prev_month = month
    for wd, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        b.append('<text class="m" x="%d" y="%d" text-anchor="end" font-size="10" fill="%s">%s</text>' % (x0 - 8, y0 + wd * step + 9, c["dim"], name))
    # cells, one group per week so the columns can fade in left to right
    last_day = None
    for i, wk in enumerate(weeks):
        css.append(".w%d{animation:in .5s ease-out %.2fs both}" % (i, i * 0.025))
        cells = []
        for d in wk["contributionDays"]:
            x, y = x0 + i * step, y0 + d["weekday"] * step
            cells.append('<rect class="l%d" x="%d" y="%d" width="%d" height="%d" rx="2.5"/>' % (LEVEL.get(d["contributionLevel"], 0), x, y, cell, cell))
            last_day = (x, y)
        b.append('<g class="w%d">%s</g>' % (i, "".join(cells)))
    if last_day:
        b.append('<rect class="td" x="%s" y="%s" width="%d" height="%d" rx="3.5" fill="none" stroke="%s" stroke-width="1.4"/>'
                 % (last_day[0] - 2.5, last_day[1] - 2.5, cell + 5, cell + 5, c["teal"]))
    # legend
    ly = y0 + 7 * step + 16
    lx = W - 28 - 5 * step - 34
    b.append('<text class="m" x="%d" y="%d" text-anchor="end" font-size="10" fill="%s">less</text>' % (lx - 6, ly + 9, c["dim"]))
    for i in range(5):
        b.append('<rect class="l%d" x="%d" y="%d" width="%d" height="%d" rx="2.5"/>' % (i, lx + i * step, ly, cell, cell))
    b.append('<text class="m" x="%d" y="%d" font-size="10" fill="%s">more</text>' % (lx + 5 * step + 2, ly + 9, c["dim"]))
    b.append('<text class="m" x="28" y="%d" font-size="10" fill="%s">contribution calendar · refreshed daily</text>' % (ly + 9, c["dim"]))
    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    label = "Activity: %s contributions in the last year, shown as a weekly heatmap." % "{:,}".format(total)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">'
            '<title>%s</title><style>%s</style>%s</svg>' % (W, H, W, H, label, label, "".join(css), "".join(b)))


def main():
    token = os.environ.get("GITHUB_TOKEN")
    login = os.environ.get("LOGIN") or os.environ.get("GITHUB_REPOSITORY_OWNER")
    if not token or not login:
        sys.exit("GITHUB_TOKEN and LOGIN (or GITHUB_REPOSITORY_OWNER) must be set")
    out = sys.argv[1] if len(sys.argv) > 1 else "assets"
    cal = fetch(login, token)
    os.makedirs(out, exist_ok=True)
    for theme, c in THEMES.items():
        with open(os.path.join(out, "activity-%s.svg" % theme), "w", encoding="utf-8", newline="\n") as f:
            f.write(render(cal, c))
    print("%s: %d contributions, %s" % (login, cal["totalContributions"], dt.date.today().isoformat()))


if __name__ == "__main__":
    main()
