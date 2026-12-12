#!/usr/bin/env python3
"""
Pixel Studio (DIY edition) - renders the pixel-art SVG sections used by the
profile README. Standard library only, so it runs on a bare GitHub runner.

  python pixel-studio/generate.py                 # live data (needs GH_TOKEN)
  python pixel-studio/generate.py --sample FILE   # offline preview from a JSON dump
  python pixel-studio/generate.py --dump FILE     # also save the fetched data

Every section is written twice, NAME-dark.svg and NAME-light.svg, so the README
can swap them with <picture> to follow the viewer's GitHub theme.
"""
import argparse, datetime as dt, html, json, math, os, pathlib, random, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
U = 4  # one "pixel" of pixel art = 4 screen px

# ----------------------------------------------------------------- palettes
DARK = dict(
    bg="#151026", card="#1c1631", border="#3d3268", border2="#2a2249", outline="#0d0919",
    wall="#1f1836", wall2="#251d42", floor="#2c2244", floor2="#33284e", plank="#231a39",
    wood="#7a5236", wood2="#583a26", woodhi="#a06f47",
    metal="#3b3558", metal2="#4f4875", metalhi="#6b6496",
    text="#ece7ff", dim="#8e85b7", faint="#4a4170",
    accent="#5ef2d6", accent2="#ff6fa8", amber="#ffcf6b", green="#7dff8a", white="#ffffff",
    paper="#e9e2cf", status="#100c1f",
    levels=["#2a2346", "#1d5a54", "#27937f", "#45d0b3", "#a6ffe9"],
)
LIGHT = dict(
    bg="#fbf6ec", card="#fffaf1", border="#cdb894", border2="#e6d7bb", outline="#3a2c46",
    wall="#f1e4cc", wall2="#ead9ba", floor="#d6bd95", floor2="#ccb086", plank="#b99f76",
    wood="#a26b43", wood2="#7c4f30", woodhi="#c58a5a",
    metal="#7f789f", metal2="#9b94bc", metalhi="#bdb7d9",
    text="#2a2140", dim="#76698f", faint="#c9b994",
    accent="#0f9c86", accent2="#d33b7a", amber="#d98c12", green="#1d9a3c", white="#ffffff",
    paper="#fffdf6", status="#3a2c46",
    levels=["#eadfc9", "#b4e2d4", "#6dc9b3", "#2ea78e", "#0f6e5c"],
)
SCREEN = dict(bg="#071615", bar="#12302c", text="#7dff8a", accent="#5ef2d6", dim="#3f8f7a")

# ------------------------------------------------------------------ sprites
# Each letter maps to a palette key; "." is transparent.
SPRITE_KEYS = dict(a="accent", b="accent2", c="amber", d="dim", t="text", o="outline",
                   g="green", w="white", f="faint")
ICONS = {
    "brain":  ["..bbbb..", ".bbtbbb.", "bbbbbtbb", "btbbbbtb", "bbbtbbbb", ".bbbbbb.", "...bb...", "...bb..."],
    "mouse":  ["........", "......bb", "..ttttbb", ".tttttto", "tttttttb", "b.t..t..", ".b......", "........"],
    "disk":   ["aaaaaaa.", "a.tttt.a", "a.tt.t.a", "aaaaaaaa", "awwwwwwa", "awddddwa", "awwwwwwa", "aaaaaaaa"],
    "chest":  ["........", ".cccccc.", "cooooooc", "cccccccc", "ccctoccc", "cccooccc", "cccccccc", "........"],
    "book":   ["bbbbbbb.", "bttttttb", "bttttttb", "bttttttb", "bttttttb", "bbbbbbbb", "btttttt.", ".bbbbbbb"],
    "flame":  ["...c....", "...cc...", "..ccc.c.", ".ccbcccc", ".cbbbcc.", "ccbbbbcc", "ccbbbbcc", ".cccccc."],
    "mail":   ["........", "aaaaaaaa", "aa....aa", "a.a..a.a", "a..aa..a", "a......a", "aaaaaaaa", "........"],
    "code":   [".aa..aa.", ".a....a.", ".a....a.", "a......a", ".a....a.", ".a....a.", ".aa..aa.", "........"],
    "eye":    ["........", "..tttt..", ".t.aa.t.", "t.aoaa.t", ".t.aa.t.", "..tttt..", "........", "........"],
    "scope":  ["..ttt...", "...t....", "...tt...", "...tt.t.", "...t..t.", "..ooo.t.", ".....tt.", "tttttttt"],
    "graph":  ["t.......", "t.....a.", "t....a.a", "t.a.a...", "t..a....", "ta......", "tttttttt", "........"],
    "chip":   ["..t.t.t.", ".ggggggg", "tgoooogg", ".goooogt", "tgoooogg", ".gggggg.", "..t.t.t.", "........"],
    "server": ["tttttttt", "to.a...t", "tttttttt", "to.g...t", "tttttttt", "to.a...t", "tttttttt", "........"],
    "branch": [".a....a.", "aaa..aaa", ".a....a.", ".a...a..", ".a..a...", ".aaa....", ".a......", "aaa....."],
    "term":   ["tttttttt", "t......t", "t.g....t", "t..g...t", "t.g.gg.t", "t......t", "tttttttt", "........"],
    "star":   ["...c....", "...c....", "..ccc...", "ccccccc.", ".ccccc..", "..ccc...", ".cc.cc..", ".c...c.."],
    "commit": ["........", "...aa...", "..a..a..", "aaa..aaa", "..a..a..", "...aa...", "........", "........"],
}
MOUSE = [  # side view, facing right
    "........pp..",
    "....ggggpp..",
    "...gggggggk.",
    "pp.ggggggggp",
    "..p.g...g...",
]
MOUSE_PAL = dict(g="#bdb6cf", p="#ff9fbd", k="#111111")


# ------------------------------------------------------------------ helpers
def esc(s):
    return html.escape(str(s), quote=True)


GLYPHS = json.loads((HERE / "fonts" / "glyphs.json").read_text())


def width_of(text, size, fam):
    return len(text) * size * (1.0 if fam == "P2P" else 0.4)


def fit(text, size, fam, maxw):
    per = size * (1.0 if fam == "P2P" else 0.4)
    n = int(maxw // per)
    return text if len(text) <= n else text[: max(1, n - 3)].rstrip() + "..."


def wrap(text, n, lines):
    words, out, cur = (text or "").split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= n:
            cur = f"{cur} {w}".strip()
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: n - 3].rstrip() + "..."
    return out


def ago(iso, now):
    if not iso:
        return ""
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    d = (now - t).total_seconds() / 86400
    if d < 1:
        return f"{max(1, int(d * 24))}h"
    if d < 14:
        return f"{int(d)}d"
    if d < 60:
        return f"{int(d // 7)}w"
    if d < 365:
        return f"{int(d // 30)}mo"
    return f"{int(d // 365)}y"


class SVG:
    """Tiny pixel-art canvas. Coordinates passed to px()/sprite() are in art pixels (U)."""

    def __init__(self, w, h, title, pal):
        self.w, self.h, self.title, self.p = w, h, title, pal
        self.parts, self.css, self.defs, self.glyphs = [], [], [], set()

    def add(self, s):
        self.parts.append(s)

    def px(self, x, y, w, h, fill, extra=""):
        self.add(f'<rect x="{x*U:g}" y="{y*U:g}" width="{w*U:g}" height="{h*U:g}" fill="{fill}"{extra}/>')

    def rect(self, x, y, w, h, fill, extra=""):  # screen px
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}"{extra}/>')

    def sprite(self, x, y, rows, pal=None, scale=U, cls=None):
        """Draw a sprite at screen px (x, y), merging horizontal runs into one rect each."""
        pal = pal or {k: self.p[v] for k, v in SPRITE_KEYS.items()}
        g = [f'<g{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>']
        for j, row in enumerate(rows):
            i = 0
            while i < len(row):
                ch = row[i]
                if ch == ".":
                    i += 1
                    continue
                k = i
                while k < len(row) and row[k] == ch:
                    k += 1
                g.append(f'<rect x="{x+i*scale:g}" y="{y+j*scale:g}" width="{(k-i)*scale:g}" height="{scale:g}" fill="{pal[ch]}"/>')
                i = k
        g.append("</g>")
        self.add("".join(g))

    def text(self, x, y, s, size, fill, fam="P2P", anchor="start", extra=""):
        """Text drawn from the fonts' own outlines (no web fonts, so it always renders)."""
        f = GLYPHS[fam]
        k = size / f["upm"]
        chars = [c if c in f["glyphs"] else "?" for c in str(s)]
        w = sum(f["glyphs"][c][0] for c in chars) * k
        if anchor == "middle":
            x -= w / 2
        elif anchor == "end":
            x -= w
        uses, adv = [], 0
        for c in chars:
            if c != " ":
                gid = f"{fam}{ord(c)}"
                self.glyphs.add((gid, f["glyphs"][c][1]))
                uses.append(f'<use href="#{gid}" x="{adv}"/>')
            adv += f["glyphs"][c][0]
        rend = ' shape-rendering="geometricPrecision"' if fam == "VT" else ""
        self.add(f'<g transform="translate({x:.2f} {y:.2f}) scale({k:g} {-k:g})" fill="{fill}"{rend}{extra}>{"".join(uses)}</g>')

    def frame(self, x, y, w, h, fill, border, notch=U):
        """Pixel frame with notched corners (screen px)."""
        n = notch
        self.add(f'<path d="M{x+n} {y}h{w-2*n}v{n}h{n}v{h-2*n}h{-n}v{n}h{-(w-2*n)}v{-n}h{-n}v{-(h-2*n)}h{n}z" fill="{border}"/>')
        self.add(f'<path d="M{x+2*n} {y+n}h{w-4*n}v{n}h{n}v{h-4*n}h{-n}v{n}h{-(w-4*n)}v{-n}h{-n}v{-(h-4*n)}h{n}z" fill="{fill}"/>')

    def render(self):
        base = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"
        glyphs = "".join(f'<path id="{gid}" d="{d}"/>' for gid, d in sorted(self.glyphs))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" shape-rendering="crispEdges" role="img" aria-label="{esc(self.title)}">'
                f'<title>{esc(self.title)}</title><style>{base}{"".join(self.css)}</style>'
                f'<defs>{glyphs}{"".join(self.defs)}</defs>{"".join(self.parts)}</svg>')


# ------------------------------------------------------------- data: GitHub
GQL_MAIN = """
query($login:String!, $from:DateTime!) {
  user(login:$login) {
    id login name createdAt
    followers { totalCount }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name description url stargazerCount forkCount pushedAt isArchived
        primaryLanguage { name color }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } }
      }
    }
    year: contributionsCollection(from: $from) { totalCommitContributions totalPullRequestContributions }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def gql(token, query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "pixel-studio"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise SystemExit(f"GraphQL error: {out['errors']}")
    return out["data"]


def fetch_github(cfg, token, now):
    login = cfg["username"]
    u = gql(token, GQL_MAIN, {"login": login, "from": f"{now.year}-01-01T00:00:00Z"})["user"]
    repos = [r for r in u["repositories"]["nodes"]]

    # languages: bytes summed over the user's own public repos
    excl = set(cfg.get("languages", {}).get("exclude", []))
    sizes, colors = {}, {}
    for r in repos:
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            if n in excl:
                continue
            sizes[n] = sizes.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or "#8e85b7"
    total = sum(sizes.values()) or 1
    langs = [dict(name=n, color=colors[n], pct=round(100 * s / total, 1))
             for n, s in sorted(sizes.items(), key=lambda kv: -kv[1])][: cfg.get("languages", {}).get("top", 6)]

    # latest commits by the user across the most recently pushed repos
    recent = [r["name"] for r in repos if not r["isArchived"]][: cfg.get("commit_repos", 8)]
    commits = []
    if recent:
        parts = [f'r{i}: repository(owner:$login, name:{json.dumps(n)}) {{ name defaultBranchRef {{ target {{ ... on Commit {{ '
                 f'history(first: 4, author: {{id: $id}}) {{ nodes {{ messageHeadline committedDate }} }} }} }} }} }}'
                 for i, n in enumerate(recent)]
        q = "query($login:String!, $id:ID!) {" + " ".join(parts) + "}"
        d = gql(token, q, {"login": login, "id": u["id"]})
        for v in d.values():
            if not v or not v.get("defaultBranchRef"):
                continue
            for c in v["defaultBranchRef"]["target"]["history"]["nodes"]:
                commits.append(dict(repo=v["name"], msg=c["messageHeadline"], date=c["committedDate"]))
        commits.sort(key=lambda c: c["date"], reverse=True)

    days = [dict(date=d["date"], count=d["contributionCount"])
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]

    return dict(
        user=dict(login=u["login"], name=u["name"] or u["login"], created=u["createdAt"],
                  followers=u["followers"]["totalCount"]),
        stats=dict(commits_year=u["year"]["totalCommitContributions"],
                   prs=u["pullRequests"]["totalCount"],
                   stars=sum(r["stargazerCount"] for r in repos),
                   repos=u["repositories"]["totalCount"],
                   contrib_12m=u["contributionsCollection"]["contributionCalendar"]["totalContributions"]),
        days=days, languages=langs, commits=commits[:12],
        repos={r["name"]: dict(description=r["description"] or "", url=r["url"], stars=r["stargazerCount"],
                               forks=r["forkCount"], pushed=r["pushedAt"],
                               lang=(r["primaryLanguage"] or {}).get("name"),
                               color=(r["primaryLanguage"] or {}).get("color")) for r in repos},
    )


WMO = [((0,), "clear"), ((1, 2), "partly"), ((3,), "cloudy"), ((45, 48), "fog"),
       (tuple(range(51, 68)) + (80, 81, 82), "rain"), (tuple(range(71, 78)) + (85, 86), "snow"),
       ((95, 96, 99), "storm")]


def fetch_weather(cfg):
    loc = cfg["location"]
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={loc['lat']}&longitude={loc['lon']}"
           f"&current=temperature_2m,weather_code,is_day&timezone=auto")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "pixel-studio"}), timeout=20) as r:
            c = json.load(r)["current"]
        kind = next((k for codes, k in WMO if c["weather_code"] in codes), "cloudy")
        return dict(temp=round(c["temperature_2m"]), kind=kind, is_day=bool(c["is_day"]))
    except Exception as e:  # weather is decoration; never fail the run over it
        print("weather unavailable:", e)
        return dict(temp=None, kind="clear", is_day=True)


# --------------------------------------------------------------- derived
def streaks(days, today):
    counts = {d["date"]: d["count"] for d in days}
    best = run = 0
    for d in sorted(counts):
        run = run + 1 if counts[d] > 0 else 0
        best = max(best, run)
    cur, day = 0, today
    if counts.get(day.isoformat(), 0) == 0:
        day -= dt.timedelta(days=1)
    while counts.get(day.isoformat(), 0) > 0:
        cur += 1
        day -= dt.timedelta(days=1)
    active = sum(1 for v in counts.values() if v > 0)
    return cur, best, active, len(counts)


# ================================================================ sections
def room(data, cfg, pal, now_local):
    W, H = 210, 92
    s = SVG(W * U, H * U, f"{data['user']['name']}'s pixel studio", pal)
    p = pal
    wx = data["weather"]

    # wall + subtle wallpaper
    s.px(0, 0, W, 68, p["wall"])
    for yy in range(4, 66, 8):
        for xx in range((yy // 8) % 2 * 4 + 2, W, 8):
            s.px(xx, yy, 1, 1, p["wall2"])
    s.px(0, 66, W, 2, p["wood2"])  # skirting
    # floor
    s.px(0, 68, W, 16, p["floor"])
    for i, yy in enumerate(range(68, 84, 4)):
        s.px(0, yy, W, 1, p["plank"])
        for xx in range((i * 13) % 24, W, 24):
            s.px(xx, yy, 1, 4, p["plank"])
    # rug
    for k, (x0, x1) in enumerate([(78, 136), (74, 140), (72, 142), (74, 140)]):
        s.px(x0, 74 + k, x1 - x0, 1, p["accent2"], ' opacity="0.35"')

    # ---- window with live weather
    sky = {True: {"clear": ["#6cb6ff", "#8cc8ff", "#b2dcff"], "partly": ["#78b4e8", "#96c6ee", "#b9daf3"],
                  "cloudy": ["#8a9bb3", "#9aaac0", "#aebbcd"], "fog": ["#a9b2bf", "#b8c0cb", "#c8cfd8"],
                  "rain": ["#5f7088", "#6c7e96", "#7c8ea6"], "snow": ["#a8b8cc", "#b9c7d8", "#cbd6e3"],
                  "storm": ["#3b4258", "#474f68", "#555e78"]},
           False: {k: ["#0c1030", "#141a40", "#1d2552"] for k in
                   ("clear", "partly", "cloudy", "fog", "rain", "snow", "storm")}}[wx["is_day"]][wx["kind"]]
    s.defs.append(f'<clipPath id="win"><rect x="{10*U}" y="{10*U}" width="{46*U}" height="{32*U}"/></clipPath>')
    s.px(8, 8, 50, 36, p["wood2"])
    s.add('<g clip-path="url(#win)">')
    for k, c in enumerate(sky):
        s.px(10, 10 + k * 11, 46, 11, c)
    if not wx["is_day"]:
        rnd = random.Random(7)
        for k in range(14):
            x, y = rnd.randrange(11, 55), rnd.randrange(11, 30)
            s.px(x, y, 1, 1, "#ffffff", f' class="tw" style="animation-delay:{rnd.random()*3:.2f}s"')
        s.sprite(44 * U, 13 * U, ["..ww.", ".www.", "www..", "www..", ".www.", "..ww."], {"w": "#f4efd0"})
    elif wx["kind"] in ("clear", "partly"):
        s.sprite(42 * U, 13 * U, ["..yyy..", ".yyyyy.", "yyyyyyy", "yyyyyyy", "yyyyyyy", ".yyyyy.", "..yyy.."],
                 {"y": "#ffe27a"}, cls="sun")
    cloud = ["...www....", ".wwwwww...", "wwwwwwwwww", ".wwwwwwww."]
    ncl = {"clear": 0, "partly": 2, "cloudy": 3, "fog": 3, "rain": 3, "snow": 3, "storm": 3}[wx["kind"]]
    ccol = "#ffffff" if wx["kind"] in ("clear", "partly") else ("#d7dce6" if wx["is_day"] else "#39406a")
    if wx["kind"] == "storm":
        ccol = "#5a6078"
    for k in range(ncl):
        s.add(f'<g class="drift" style="animation-duration:{38+k*11}s;animation-delay:-{k*13}s">')
        s.sprite((6 + k * 17) * U, (12 + (k % 2) * 6) * U, cloud, {"w": ccol})
        s.add("</g>")
    if wx["kind"] in ("rain", "storm"):
        rnd = random.Random(3)
        for k in range(22):
            x = rnd.randrange(10, 56)
            s.px(x, 8, 0.5, 2, "#bcd6ff", f' class="rain" style="animation-delay:{rnd.random()*0.8:.2f}s"')
    if wx["kind"] == "snow":
        rnd = random.Random(5)
        for k in range(18):
            s.px(rnd.randrange(10, 56), 8, 1, 1, "#ffffff",
                 f' class="snow" style="animation-delay:{rnd.random()*4:.2f}s;animation-duration:{3+rnd.random()*2:.1f}s"')
    if wx["kind"] == "fog":
        for k in range(3):
            s.px(10, 26 + k * 4, 46, 2, "#ffffff", ' opacity="0.35"')
    if wx["kind"] == "storm":
        s.add(f'<polygon class="bolt" points="{30*U},{14*U} {27*U},{22*U} {30*U},{22*U} {28*U},{30*U} {34*U},{20*U} {31*U},{20*U} {33*U},{14*U}" fill="#fff6a0"/>')
    # Rome-ish skyline silhouette (dome + lantern + roofs)
    city = "#2a3150" if wx["is_day"] else "#070a1c"
    win = "#ffd77a"
    for x0, w0, h0 in [(10, 7, 6), (17, 5, 9), (22, 6, 5), (40, 6, 7), (46, 5, 10), (51, 5, 6)]:
        s.px(x0, 42 - h0, w0, h0, city)
        if not wx["is_day"]:
            s.px(x0 + 2, 42 - h0 + 2, 1, 1, win)
    for row, (x0, w0) in enumerate([(31, 3), (30, 5), (29, 7), (28, 9), (28, 9), (27, 11), (27, 11)]):
        s.px(x0, 33 + row, w0, 1, city)
    s.px(32, 30, 1, 3, city)
    s.px(26, 40, 13, 2, city)
    s.add("</g>")
    s.px(32, 10, 1, 32, p["wood2"])  # mullion
    s.px(10, 25, 46, 1, p["wood2"])
    s.px(6, 44, 54, 2, p["woodhi"])  # sill
    s.px(6, 46, 54, 1, p["wood2"])
    loc = cfg["location"]["label"].upper()
    temp = "--" if wx["temp"] is None else f"{wx['temp']}\u00b0C"
    kind = {"partly": "PARTLY CLOUDY", "storm": "THUNDERSTORM"}.get(wx["kind"], wx["kind"].upper())
    s.text(8 * U, 52 * U, f"{loc} {temp} {kind}", 8, p["dim"])

    # ---- plant on the floor under the window
    s.add('<g class="sway">')
    s.sprite(44 * U, 52 * U, ["..g..g..", ".gg.gg.g", "g.ggg.gg", ".g.gg.g.", "..ggg...", "...g...."],
             {"g": "#4fbf6a"})
    s.add("</g>")
    s.sprite(45 * U, 58 * U, ["oooooo", ".tttt.", ".tttt.", ".tttt.", "..tt.."],
             {"o": p["wood2"], "t": "#c0603a"})

    # ---- gear (mechanical engineering)
    gear = []
    for j in range(15):
        row = ""
        for i in range(15):
            dx, dy = i - 7, j - 7
            d = math.hypot(dx, dy)
            a = (math.degrees(math.atan2(dy, dx)) + 360) % 45
            if d < 2.2:
                row += "."
            elif d <= 4.8:
                row += "m"
            elif d <= 7.2 and (a < 13 or a > 32):
                row += "m"
            else:
                row += "."
        gear.append(row)
    s.sprite(60 * U, 2 * U, gear, {"m": p["metalhi"]}, cls="gear")

    # ---- neuron poster with travelling spike
    s.px(130, 8, 20, 22, p["outline"])
    s.px(131, 9, 18, 20, p["paper"])
    neu = "#5a4b8a"
    s.px(134, 17, 3, 3, p["accent2"])  # soma
    for (x, y) in [(133, 15), (132, 14), (131, 13), (133, 21), (132, 22), (135, 15), (135, 14), (136, 13), (137, 12)]:
        s.px(x, y, 1, 1, neu)
    s.px(137, 18, 9, 1, neu)  # axon
    for (x, y) in [(146, 17), (147, 16), (146, 19), (147, 20), (147, 18)]:
        s.px(x, y, 1, 1, neu)
    s.px(137, 18, 1, 1, p["amber"], ' class="spike"')
    s.text(140 * U, 27 * U, "AP", 8, neu, anchor="middle")

    # ---- desk
    s.px(58, 50, 94, 3, p["woodhi"])
    s.px(58, 53, 94, 3, p["wood"])
    s.px(60, 56, 3, 18, p["wood2"])
    s.px(147, 56, 3, 18, p["wood2"])
    s.px(63, 56, 2, 1, p["wood2"])

    # mug + steam
    s.px(61, 45, 5, 5, p["accent"])
    s.px(66, 46, 1, 3, p["accent"])
    s.px(62, 45, 3, 1, p["wood2"])
    for k in range(3):
        s.px(62 + k, 43, 1, 1, p["dim"], f' class="steam" style="animation-delay:{k*0.6:.1f}s"')

    # ---- monitor with scrolling commits
    s.px(70, 18, 56, 30, p["metal"])
    s.px(70, 18, 56, 1, p["metalhi"])
    s.px(73, 21, 50, 24, SCREEN["bg"])
    s.px(73, 21, 50, 5, SCREEN["bar"])
    s.text(75 * U, 25 * U - 2, "lab $ git log --oneline", 16, SCREEN["accent"], fam="VT")
    s.px(96, 48, 4, 2, p["metal2"])
    s.px(91, 49, 14, 1, p["metal2"])
    s.px(123, 46, 1, 1, p["green"], ' class="led"')
    lines = []
    for c in data["commits"][: cfg.get("monitor_commits", 6)]:
        lines.append((SCREEN["accent"], f"> {c['repo']}  {ago(c['date'], data['now'])}"))
        lines.append((SCREEN["text"], "  " + c["msg"]))
    if not lines:
        lines = [(SCREEN["dim"], "  no public commits yet")]
    top, lh, area = 26 * U, 16, 19 * U
    s.defs.append(f'<clipPath id="scr"><rect x="{73*U}" y="{top}" width="{50*U}" height="{area}"/></clipPath>')
    s.add('<g clip-path="url(#scr)"><g class="scroll">')
    for rep in range(2):
        for k, (col, t) in enumerate(lines):
            y = top + 14 + (rep * len(lines) + k) * lh
            s.text(75 * U, y, fit(t, 16, "VT", 47 * U), 16, col, fam="VT")
    s.add("</g></g>")
    scroll_h = len(lines) * lh
    s.css.append(f".scroll{{animation:scroll {len(lines)*1.6:.1f}s linear infinite}}"
                 f"@keyframes scroll{{to{{transform:translateY(-{scroll_h}px)}}}}")
    # scanlines
    for yy in range(21 * U, 45 * U, 3):
        s.rect(73 * U, yy, 50 * U, 1, "#000000", ' opacity="0.18"')

    # ---- desk lamp (pool of warm light on the desk)
    beam = "#fff0b8" if pal is DARK else p["amber"]
    s.add('<g class="glow">')
    s.px(124, 50, 22, 1, beam, ' opacity="0.45"')
    s.px(127, 51, 16, 1, beam, ' opacity="0.25"')
    s.add("</g>")
    s.px(137, 48, 9, 2, p["metal2"])
    s.px(141, 38, 1, 10, p["metal2"])
    for k in range(5):
        s.px(140 - k, 37 - (k + 1) // 2, 1, 1, p["metal2"])
    s.sprite(130 * U, 34 * U, ["...bbb.", ".bbbbbb", "bbbbbbb", "ccccccc"], {"b": p["accent2"], "c": p["amber"]})

    # ---- bookshelf: one book per language
    s.px(154, 8, 50, 60, p["wood2"])
    s.px(156, 10, 46, 56, p["wall2"] if pal is LIGHT else "#18122b")
    for yy in (26, 44, 62):
        s.px(154, yy, 50, 2, p["woodhi"])
    langs = data["languages"]
    bx = 158
    mx = max([l["pct"] for l in langs] or [1])
    for l in langs[:8]:
        h = 8 + round(6 * l["pct"] / mx)
        s.px(bx, 26 - h, 4, h, l["color"] or p["dim"])
        s.px(bx, 26 - h + 2, 4, 1, "#000000", ' opacity="0.25"')
        s.px(bx, 26 - h, 1, h, "#ffffff", ' opacity="0.18"')
        bx += 5
    # middle shelf: brain in a jar + microcontroller
    s.px(158, 31, 12, 13, "#9fd9ff", ' opacity="0.25"')
    s.px(158, 31, 12, 1, "#cfefff", ' opacity="0.6"')
    s.px(159, 29, 10, 2, p["metal2"])
    s.sprite(160 * U, 35 * U, [".bbbbbb.", "bbtbbbbb", "bbbbbtbb", "btbbbbbb", ".bbbbbb.", "...bb..."],
             {"b": "#ff8fb4", "t": "#d45583"})
    for k, (x, y) in enumerate([(159, 34), (168, 36), (163, 33), (166, 41)]):
        s.px(x, y, 1, 1, p["amber"], f' class="tw" style="animation-delay:{k*0.45:.2f}s;animation-duration:1.8s"')
    s.px(176, 39, 22, 5, "#1f7a4a")
    s.px(181, 40, 6, 3, "#111111")
    for k in range(5):
        s.px(177 + k * 4, 43, 1, 1, "#d9c27a")
    s.px(195, 40, 1, 1, "#ff4d4d", ' class="led"')
    # bottom shelf: journals + cactus
    for k, (w0, c) in enumerate([(18, p["accent"]), (16, p["accent2"]), (19, p["amber"])]):
        s.px(160, 59 - k * 3, w0, 3, c)
        s.px(160, 59 - k * 3, w0, 1, "#ffffff", ' opacity="0.2"')
    s.sprite(190 * U, 52 * U, ["..g...", ".gg.g.", ".gggg.", "..gg..", "tttttt", ".tttt."],
             {"g": "#4fbf6a", "t": "#c0603a"})

    # ---- lab mouse walking with a DeepLabCut-style tracking dot
    s.add('<g transform="translate(0,0)"><g class="walk">')
    s.sprite(0, 0, MOUSE, MOUSE_PAL)
    s.rect(10 * U, 2 * U, 4, 4, p["accent"], ' class="tw" style="animation-duration:0.8s"')
    s.add("</g></g>")
    s.css.append(
        f".walk{{transform-box:fill-box;transform-origin:center;animation:walk 16s steps(64) infinite}}"
        f"@keyframes walk{{0%{{transform:translate({20*U}px,{72*U}px) scaleX(1)}}"
        f"45%{{transform:translate({112*U}px,{72*U}px) scaleX(1)}}50%{{transform:translate({112*U}px,{72*U}px) scaleX(-1)}}"
        f"95%{{transform:translate({20*U}px,{72*U}px) scaleX(-1)}}100%{{transform:translate({20*U}px,{72*U}px) scaleX(1)}}}}")

    # ---- status bar
    s.px(0, 84, W, 8, p["status"])
    sb = "#ece7ff" if pal is DARK else "#fbf6ec"
    shelf = "  ".join(f"{l['name']} {l['pct']:.0f}%" for l in langs[:5]) or "no languages yet"
    s.text(3 * U, 89 * U + 2, "SHELF", 8, p["amber"])
    x = 3 * U + 48
    for l in langs[:5]:
        s.rect(x, 87 * U + 2, 8, 8, l["color"] or p["dim"])
        t = f"{l['name']} {l['pct']:.0f}%"
        s.text(x + 12, 89 * U + 4, t, 16, sb, fam="VT")
        x += 12 + width_of(t, 16, "VT") + 14
    s.text((W - 3) * U, 89 * U + 4, now_local.strftime("updated %d %b %Y"), 16, sb, fam="VT", anchor="end")

    s.css.append(
        ".tw{animation:tw 3s steps(2) infinite}@keyframes tw{50%{opacity:.15}}"
        ".drift{animation:drift 40s linear infinite}@keyframes drift{from{transform:translateX(-90px)}to{transform:translateX(200px)}}"
        ".rain{animation:rain .8s linear infinite}@keyframes rain{to{transform:translateY(140px)}}"
        ".snow{animation:snow 4s linear infinite}@keyframes snow{to{transform:translate(8px,140px)}}"
        ".bolt{animation:bolt 5s steps(1) infinite;opacity:0}@keyframes bolt{0%,93%{opacity:0}94%,96%{opacity:1}97%,100%{opacity:0}}"
        ".sun{transform-box:fill-box;transform-origin:center;animation:pulse 4s ease-in-out infinite}@keyframes pulse{50%{opacity:.85}}"
        ".gear{transform-box:fill-box;transform-origin:center;animation:spin 12s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}"
        f".spike{{animation:spike 1.6s steps(9) infinite}}@keyframes spike{{to{{transform:translateX({9*U}px)}}}}"
        ".steam{animation:steam 1.8s ease-out infinite}@keyframes steam{0%{transform:translateY(0);opacity:.8}100%{transform:translateY(-14px);opacity:0}}"
        ".led{animation:tw 1.2s steps(1) infinite}"
        ".glow{animation:glow 5s ease-in-out infinite}@keyframes glow{50%{opacity:.7}}"
        ".sway{transform-box:fill-box;transform-origin:bottom center;animation:sway 4s ease-in-out infinite}@keyframes sway{50%{transform:rotate(3deg)}}")
    return s.render()


def header(key, hdr, pal):
    s = SVG(840, 52, hdr["title"], pal)
    p = pal
    s.sprite(4, 10, ICONS.get(hdr.get("icon", "star"), ICONS["star"]), scale=4)
    title = "> " + hdr["title"].upper()
    s.text(48, 34, title, 16, p["text"])
    cx = 48 + width_of(title, 16, "P2P") + 8
    s.rect(cx, 18, 12, 16, p["accent"], ' class="cur"')
    for x in range(0, 840, 8):
        s.rect(x, 46, 4, 4, p["border"])
    s.rect(0, 46, 4, 4, p["accent"], ' class="run"')
    s.css.append(".cur{animation:tw 1.1s steps(1) infinite}@keyframes tw{50%{opacity:0}}"
                 ".run{animation:run 6s steps(105) infinite}@keyframes run{to{transform:translateX(840px)}}")
    return s.render()


def about(data, cfg, pal):
    a = cfg["about"]
    s = SVG(840, 212, f"About {cfg['name']}", pal)
    p = pal
    s.frame(0, 0, 840, 212, p["card"], p["border"])
    # terminal
    s.frame(16, 16, 420, 180, p["bg"], p["border2"])
    s.rect(24, 24, 404, 20, p["border2"])
    for k, c in enumerate([p["accent2"], p["amber"], p["accent"]]):
        s.rect(32 + k * 14, 30, 8, 8, c)
    s.text(232, 40, "whoami.sh", 16, p["dim"], fam="VT", anchor="middle")
    for k, (key, val) in enumerate(a["lines"][:5]):
        y = 74 + k * 26
        s.text(36, y, f"{key:<5}", 20, p["accent"], fam="VT")
        s.text(36 + 6 * 8, y, ":", 20, p["dim"], fam="VT")
        s.text(36 + 8 * 8, y, fit(val, 20, "VT", 330), 20, p["text"], fam="VT")
    s.text(36, 74 + 5 * 26 - 4, ">", 20, p["accent"], fam="VT")
    s.rect(50, 74 + 5 * 26 - 18, 8, 16, p["accent"], ' class="cur"')
    # journey map
    s.text(460, 44, "JOURNEY", 8, p["dim"])
    s.sprite(560, 36, ["bb", "bb"], scale=4)
    s.text(574, 44, "= NOW", 8, p["dim"])
    stops = a["journey"]
    n = len(stops) + 1
    xs = [476 + i * (340 / (n - 1)) for i in range(n)]
    ys = [130 if i % 2 == 0 else 92 for i in range(n)]
    for i in range(n - 1):
        x0, y0, x1, y1 = xs[i], ys[i], xs[i + 1], ys[i + 1]
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) // 8)
        for k in range(1, steps):
            t = k / steps
            col = p["faint"] if i == n - 2 else p["accent"]
            s.rect(round((x0 + (x1 - x0) * t) / 4) * 4, round((y0 + (y1 - y0) * t) / 4) * 4, 4, 4, col)
    for i, (x, y) in enumerate(zip(xs, ys)):
        last = i == n - 1
        here = i == n - 2
        col = p["faint"] if last else (p["accent2"] if here else p["accent"])
        s.rect(x - 8, y - 8, 16, 16, p["outline"])
        s.rect(x - 6, y - 6, 12, 12, col, ' class="blink"' if last else "")
        label = "?" if last else stops[i]
        ly = y + 30 if y > 100 else y - 18
        s.text(x, ly, label, 8, p["dim"] if last else (p["accent2"] if here else p["text"]), anchor="middle")
        if here:
            my = y - 54 if y < 100 else y - 40
            s.sprite(x - 9, my, ["..bb..", ".bbbb.", "bbbbbb", "bbbbbb", ".bbbb.", "..bb..", "..bb..", "...b.."],
                     scale=3, cls="hop")
    s.css.append(".cur{animation:tw 1.1s steps(1) infinite}@keyframes tw{50%{opacity:0}}"
                 ".blink{animation:tw 2s steps(1) infinite}"
                 ".hop{animation:hop 1.2s steps(2) infinite}@keyframes hop{50%{transform:translateY(-4px)}}")
    return s.render()


def hud(data, cfg, pal, today):
    st = data["stats"]
    cur, best, active, total = streaks(data["days"], today)
    s = SVG(840, 132, "Commits, pull requests, stars and best streak", pal)
    p = pal
    s.frame(0, 0, 840, 132, p["card"], p["border"])
    since = data["user"]["created"][:4]
    lvl = max(1, today.year - int(since) + 1)
    s.text(20, 30, f"LVL {lvl}", 8, p["amber"])
    s.text(80, 30, f"PLAYER {data['user']['login'].upper()}  SINCE {since}", 8, p["text"])
    s.text(820, 30, f"ACTIVE DAYS {active}/{total}", 8, p["dim"], anchor="end")
    # xp bar = share of active days in the last 12 months
    bx, bw = 20, 800
    s.rect(bx, 38, bw, 12, p["outline"])
    fill = int((bw - 4) * (active / max(1, total)) // 4) * 4
    s.rect(bx + 2, 40, fill, 8, p["accent"])
    for x in range(bx + 2, bx + 2 + fill, 8):
        s.rect(x, 40, 4, 2, "#ffffff", ' opacity="0.3"')
    tiles = [("commit", f"COMMITS {today.year}", st["commits_year"]), ("branch", "PULL REQS", st["prs"]),
             ("star", "STARS", st["stars"]), ("disk", "REPOS", st["repos"]), ("flame", "BEST STREAK", f"{best}d")]
    tw = 156
    for k, (icon, label, val) in enumerate(tiles):
        x = 20 + k * (tw + 5)
        s.frame(x, 60, tw, 56, p["bg"], p["border2"])
        s.sprite(x + 12, 72, ICONS[icon], scale=4, cls="bob" if icon == "flame" else None)
        s.text(x + 54, 82, label, 8, p["dim"])
        s.text(x + 54, 104, str(val), 16, p["text"])
    s.css.append(".bob{animation:bob 1s steps(2) infinite}@keyframes bob{50%{transform:translateY(-2px)}}")
    return s.render()


def card(repo_name, info, idx, pal, now):
    s = SVG(412, 136, f"{repo_name}: {info.get('description','')}", pal)
    p = pal
    s.frame(0, 0, 412, 136, p["card"], p["border"])
    s.sprite(16, 16, ICONS["disk"], scale=3)
    s.text(50, 36, fit(repo_name, 24, "VT", 340), 24, p["accent"], fam="VT")
    for k, line in enumerate(wrap(info.get("description") or "No description yet.", 50, 3)):
        s.text(18, 64 + k * 18, line, 18, p["text"], fam="VT")
    y = 118
    if info.get("lang"):
        s.rect(18, y - 10, 10, 10, info.get("color") or p["dim"])
        s.text(34, y, info["lang"], 18, p["dim"], fam="VT")
    s.sprite(200, y - 14, ICONS["star"], scale=2)
    s.text(220, y, str(info.get("stars", 0)), 18, p["dim"], fam="VT")
    if info.get("pushed"):
        s.text(394, y, "updated " + ago(info["pushed"], now), 18, p["dim"], fam="VT", anchor="end")
    s.rect(396, 16, 4, 4, p["accent2"], f' class="blink" style="animation-delay:{idx*0.4:.1f}s"')
    s.css.append(".blink{animation:tw 2.4s steps(1) infinite}@keyframes tw{50%{opacity:0}}")
    return s.render()


def inventory(cfg, pal):
    items = cfg["toolkit"]
    cols, sw, sh, gap = 5, 152, 60, 10
    rows = math.ceil(len(items) / cols)
    H = 24 + rows * sh + (rows - 1) * gap + 24
    s = SVG(840, H, "Toolkit: " + ", ".join(i["label"] for i in items), pal)
    p = pal
    s.frame(0, 0, 840, H, p["card"], p["border"])
    pos = []
    for k, it in enumerate(items):
        r, c = divmod(k, cols)
        x, y = 24 + c * (sw + gap), 24 + r * (sh + gap)
        pos.append((x, y))
        s.frame(x, y, sw, sh, p["bg"], p["border2"])
        s.sprite(x + 12, y + 18, ICONS.get(it.get("icon"), ICONS["star"]), scale=3)
        avail, size = sw - 46, 20
        while width_of(it["label"], size, "VT") > avail and size > 18:
            size -= 2
        if width_of(it["label"], size, "VT") <= avail:
            lines = [it["label"]]
        else:
            lines = wrap(it["label"].replace("-", "- "), int(avail // (size * 0.4)), 2)
            lines = [ln.replace("- ", "-") for ln in lines]
        for j, ln in enumerate(lines):
            s.text(x + 44, y + 37 + (j - (len(lines) - 1) / 2) * 18, ln, size, p["text"], fam="VT")
    # a selection cursor that hops from slot to slot
    s.add('<g class="sel">')
    s.add(f'<path d="M0 0h16v4h-12v12h-4z M{sw} 0v16h-4v-12h-12v-4z M0 {sh}v-16h4v12h12v4z M{sw} {sh}h-16v-4h12v-12h4z" '
          f'fill="{p["amber"]}" transform="translate({pos[0][0]},{pos[0][1]})"/>')
    s.add("</g>")
    n = len(pos)
    frames = "".join(f"{k*100/n:.2f}%{{transform:translate({x-pos[0][0]}px,{y-pos[0][1]}px)}}" for k, (x, y) in enumerate(pos))
    s.css.append(f".sel{{animation:sel {n*1.2:.1f}s steps(1) infinite}}@keyframes sel{{{frames}}}")
    return s.render()


def log(data, pal, today):
    cur, best, active, total = streaks(data["days"], today)
    s = SVG(840, 200, "The last 26 weeks of contributions, the streak and the year", pal)
    p = pal
    s.frame(0, 0, 840, 200, p["card"], p["border"])
    days = {d["date"]: d["count"] for d in data["days"]}
    # align: last column holds the current week (Sunday-first like GitHub)
    end = today
    start = end - dt.timedelta(days=(end.weekday() + 1) % 7 + 7 * 25)
    mx = max([v for v in days.values()] + [1])
    x0, y0, cs = 28, 48, 16
    last_month = None
    for w in range(26):
        for d in range(7):
            day = start + dt.timedelta(days=w * 7 + d)
            if day > end:
                continue
            v = days.get(day.isoformat(), 0)
            lvl = 0 if v == 0 else max(1, min(4, math.ceil(4 * v / mx)))
            extra = ' class="today"' if day == end else ""
            s.rect(x0 + w * cs, y0 + d * cs, 12, 12, p["levels"][lvl], extra)
            if d == 0 and day.month != last_month:
                if last_month is not None or w < 23:
                    s.text(x0 + w * cs, y0 - 12, day.strftime("%b").upper(), 8, p["dim"])
                last_month = day.month
    for d, lab in [(1, "M"), (3, "W"), (5, "F")]:
        s.text(12, y0 + d * cs + 10, lab, 8, p["dim"])
    # legend
    lx = x0 + 44
    s.text(x0, 182, "LESS", 8, p["dim"])
    for k in range(5):
        s.rect(lx + k * 16, 172, 12, 12, p["levels"][k])
    s.text(lx + 84, 182, "MORE", 8, p["dim"])
    # stats panel
    px0 = 476
    s.sprite(px0, 48, ICONS["flame"], scale=6, cls="bob")
    s.text(px0 + 64, 66, "CURRENT STREAK", 8, p["dim"])
    s.text(px0 + 64, 92, f"{cur} DAY{'S' if cur != 1 else ''}", 16, p["amber"])
    for k, (lab, val) in enumerate([("BEST STREAK", f"{best} days"), ("LAST 12 MONTHS", f"{data['stats']['contrib_12m']} contributions"),
                                    (f"COMMITS IN {today.year}", f"{data['stats']['commits_year']}")]):
        y = 124 + k * 24
        s.text(px0, y, lab, 8, p["dim"])
        s.text(820, y + 2, val, 20, p["text"], fam="VT", anchor="end")
        for x in range(px0 + int(width_of(lab, 8, "P2P")) + 8, 820 - int(width_of(val, 20, "VT")) - 8, 8):
            s.rect(x, y - 2, 2, 2, p["faint"])
    s.css.append(".today{animation:tw 1s steps(1) infinite}@keyframes tw{50%{opacity:.3}}"
                 ".bob{animation:bob 1s steps(2) infinite}@keyframes bob{50%{transform:translateY(-3px)}}")
    return s.render()


# ==================================================================== main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--out", default="dist")
    ap.add_argument("--sample", help="render from a saved data JSON instead of calling the APIs")
    ap.add_argument("--dump", help="write the fetched data to this JSON file")
    a = ap.parse_args()

    cfg = json.loads(pathlib.Path(a.config).read_text())
    now = dt.datetime.now(dt.timezone.utc)
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(cfg["location"].get("timezone", "UTC"))
    except Exception:
        tz = dt.timezone.utc

    if a.sample:
        data = json.loads(pathlib.Path(a.sample).read_text())
        if "now" in data:
            now = dt.datetime.fromisoformat(data["now"].replace("Z", "+00:00"))
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("Set GH_TOKEN (the workflow does this for you).")
        data = fetch_github(cfg, token, now)
        data["weather"] = fetch_weather(cfg)
        data["now"] = now.isoformat()
        if a.dump:
            pathlib.Path(a.dump).write_text(json.dumps(data, indent=1))
    data["now"] = now
    local = now.astimezone(tz)
    today = local.date()

    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for mode, pal in (("dark", DARK), ("light", LIGHT)):
        files = {
            "room": room(data, cfg, pal, local),
            "about": about(data, cfg, pal),
            "hud": hud(data, cfg, pal, today),
            "log": log(data, pal, today),
            "toolkit": inventory(cfg, pal),
        }
        for key, hdr in cfg["headers"].items():
            files[f"h-{key}"] = header(key, hdr, pal)
        for i, name in enumerate(cfg["projects"]):
            files[f"card-{name}"] = card(name, data["repos"].get(name, {}), i, pal, now)
        for name, svg in files.items():
            (out / f"{name}-{mode}.svg").write_text(svg)
    print(f"wrote {len(list(out.glob('*.svg')))} SVGs to {out}/")


if __name__ == "__main__":
    main()
