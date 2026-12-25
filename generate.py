"""Builds profile.svg from live GitHub data. `python generate.py --demo` uses sample data."""
import io, json, os, sys, textwrap, urllib.request
from datetime import date, datetime, timedelta, timezone
from xml.sax.saxutils import escape

CFG = json.load(open("config.json", encoding="utf-8"))
TODAY = datetime.now(timezone.utc).date()

QUERY = """query($u:String!){ user(login:$u){
  avatarUrl(size:200)
  repositories(first:100, privacy:PUBLIC, ownerAffiliations:OWNER, isFork:false,
               orderBy:{field:PUSHED_AT, direction:DESC}){
    nodes{ name description stargazerCount pushedAt primaryLanguage{name}
      languages(first:10){ edges{ size node{name} } } } }
  pullRequests{totalCount} issues{totalCount}
  contributionsCollection{ totalCommitContributions
    contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } }
}}"""

def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": CFG["username"]}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")  # keep the old SVG
    return body["data"]["user"]

def demo():
    def repo(n, lang, desc, days, stars=0, size=1000):
        return {"name": n, "description": desc, "stargazerCount": stars,
                "pushedAt": f"{TODAY - timedelta(days=days)}T00:00:00Z",
                "primaryLanguage": {"name": lang},
                "languages": {"edges": [{"size": size, "node": {"name": lang}}]}}
    start = TODAY - timedelta(days=364 + (TODAY.weekday() + 1) % 7)
    days = [start + timedelta(i) for i in range((TODAY - start).days + 1)]
    cal = [{"date": str(d), "contributionCount": (i * 7 % 5 if i > 300 and i % 3 else 0)} for i, d in enumerate(days)]
    return {"repositories": {"nodes": [
                repo("zzodrive", "Python", "Personal cloud drive on Telegram", 0, 1, 2100),
                repo("nim-nim", "TypeScript", None, 3, size=4700),
                repo("study-helper", "Python", None, 8, size=300),
                repo("gharibe", "JavaScript", "anonymous stranger chat - clean, minimal, iMessage-inspired", 20, size=1900)]},
            "pullRequests": {"totalCount": 3}, "issues": {"totalCount": 0},
            "contributionsCollection": {"totalCommitContributions": 148, "contributionCalendar": {
                "totalContributions": 159,
                "weeks": [{"contributionDays": cal[i:i + 7]} for i in range(0, len(cal), 7)]}}}

def avatar(url, x, y, n=22, s=6):
    """GitHub profile picture as animated pixels."""
    if not url:
        return ""
    from PIL import Image
    with urllib.request.urlopen(url, timeout=30) as r:
        img = Image.open(io.BytesIO(r.read())).convert("RGBA")
    bg = Image.new("RGBA", img.size, "#0e0707")
    img = Image.alpha_composite(bg, img).convert("RGB").resize((n, n), Image.LANCZOS)
    px = "".join(
        f'<rect class="px" style="animation-delay:{(i + j) * .04 + (i * 7 + j * 13) % 9 * .03:.2f}s" '
        f'x="{x+i*s}" y="{y+j*s}" width="{s-.5}" height="{s-.5}" fill="#%02x%02x%02x"/>' % img.getpixel((i, j))
        for j in range(n) for i in range(n))
    size = n * s
    return (f'<g class="bob">{px}<rect x="{x-4}" y="{y-4}" width="{size+8}" height="{size+8}" fill="none" stroke="#e62222" stroke-width="2"/>'
            f'<rect class="r scan" x="{x}" y="{y}" width="{size}" height="3"/></g>')

# 5x7 pixel font
FONT = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.", """
0E11111F111111 1E11111E11111E 0E11101010110E 1E11111111111E 1F10101E10101F 1F10101E101010 0E11101713110F
1111111F111111 0E04040404040E 07020202021209 11121418141211 1010101010101F 111B1515111111 11191513111111
0E11111111110E 1E11111E101010 0E11111115120D 1E11111E141211 0F10100E01011E 1F040404040404 1111111111110E
11111111110A04 11111115151B11 11110A040A1111 11110A04040404 1F01020408101F
0E11131519110E 040C040404040E 0E11010204081F 1F02040201110E 02060A121F0202 1F101E0101110E 0608101E11110E
1F010204080808 0E11110E11110E 0E11110F01020C 0000001F000000 0000000000001F 00000000000C0C""".split()))

def pixel_text(text, x, y, width, delay=0.0):
    text = "".join(c for c in text.upper() if c in FONT or c == " ")[:16] or "DEV"
    s = min(14, width / (len(text) * 6))
    out = []
    for i, ch in enumerate(text):
        if ch == " ": continue
        rows = [int(FONT[ch][r:r + 2], 16) for r in range(0, 14, 2)]
        for r, bits in enumerate(rows):
            for c in range(5):
                if bits & (16 >> c):
                    d = delay + i * .18 + r * .04 + c * .02
                    out.append(f'<rect class="px" style="animation-delay:{d:.2f}s" x="{x+(i*6+c)*s:.1f}" y="{y+r*s:.1f}" width="{s-.8:.1f}" height="{s-.8:.1f}"/>')
    return "".join(out), x + len(text) * 6 * s, s

def text(x, y, s, cls="g", size=10, extra=""):
    return f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" {extra}>{escape(str(s))}</text>'

def card(y, h, title, x=36, w=688):
    return (f'<rect class="card" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'
            f'<rect class="r blink" x="{x+18}" y="{y+18}" width="7" height="7"/>' + text(x+32, y+25, title, "w b", 12))

def ago(iso):
    n = (TODAY - date.fromisoformat(iso[:10])).days
    return "today" if n <= 0 else "yesterday" if n == 1 else f"{n} days ago" if n < 30 else iso[:10]

def short(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"

def build(u):
    repos = [r for r in u["repositories"]["nodes"] if r["name"] not in CFG["hide_repos"]]
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    o, y = [], 36

    # hero
    o.append(f'<rect class="card" x="36" y="{y}" width="688" height="190" rx="8"/>')
    for i in range(28):  # floating pixels
        o.append(f'<rect class="r float" style="animation-delay:-{i*.7:.1f}s" x="{50+(i*97)%660}" y="{60+(i*53)%140}" width="3" height="3"/>')
    hero = [(24,0,18,6),(30,6,18,6),(18,12,24,12),(36,18,12,6),(12,30,24,24),(6,36,12,18),(30,30,18,12),(42,24,12,12),
            (36,36,18,6),(48,30,8,6),(12,54,12,24),(24,60,12,18),(6,78,24,8),(30,54,12,18),(36,72,18,8)]
    o.append(avatar(u.get("avatarUrl"), 52, 65))
    name, end, s = pixel_text(CFG["display_name"], 200, 74, 480)
    o.append(f'<g class="r">{name}</g>')
    o.append(f'<rect class="w blink" x="{end:.1f}" y="74" width="{s:.1f}" height="{7*s:.1f}"/>')
    line = f'> {CFG["role"]}  @{CFG["username"]}'
    o.append(f'<clipPath id="type"><rect x="200" y="180" height="24" width="{len(line)*9}" class="type"/></clipPath>')
    o.append(text(200, 196, line, "w b", 14, f'clip-path="url(#type)" textLength="{len(line)*8.4:.0f}"'))
    y += 204

    # recent activity
    recent = repos[:6]
    h = 54 + 22 * max(len(recent), 1)
    o.append(card(y, h, "recently pushed"))
    if recent:
        o.append(f'<line class="draw" x1="60" y1="{y+48}" x2="60" y2="{y+48+22*(len(recent)-1)}" stroke="#e62222" stroke-width="1.5" pathLength="1"/>')
    for i, r in enumerate(recent):
        yy = y + 52 + i * 22
        o.append(f'<g class="in" style="animation-delay:{.6+i*.15:.2f}s"><rect class="r" x="56" y="{yy-8}" width="8" height="8"/>'
                 + text(78, yy, r["name"], "w b") + text(230, yy, short(r["description"] or "", 62))
                 + text(705, yy, ago(r["pushedAt"]), "g", 10, 'text-anchor="end"') + '</g>')
    y += h + 14

    # stack: languages found in repos + extras from config
    sizes = {}
    for r in repos:
        for e in r["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    ranked = sorted(sizes, key=sizes.get, reverse=True)
    stack = list(dict.fromkeys(ranked + CFG["extra_stack"]))
    cx, cy, chips = 54, y + 40, []
    for i, l in enumerate(stack):
        w = len(l) * 7 + 24
        if cx + w > 706: cx, cy = 54, cy + 34
        chips.append(f'<g class="in" style="animation-delay:{i*.08:.2f}s"><rect class="chip" x="{cx}" y="{cy}" width="{w}" height="26" rx="5"/>'
                     + text(cx+w/2, cy+17, l, "w", 11, 'text-anchor="middle"') + '</g>')
        cx += w + 8
    h = cy - y + 42
    o.append(card(y, h, "stack")); o += chips
    y += h + 14

    # stats + languages
    o.append(card(y, 180, "stats", 36, 328))
    stats = [("commits", cc["totalCommitContributions"]), ("PRs", u["pullRequests"]["totalCount"]),
             ("issues", u["issues"]["totalCount"]), ("stars", sum(r["stargazerCount"] for r in repos)), ("repos", len(repos))]
    top = max(max(v for _, v in stats), 1)
    for i, (label, v) in enumerate(stats):
        x = 58 + i * 62
        bh = 0 if not v else max(6, 100 * (len(str(bin(v))) - 2) / (len(bin(top)) - 2))  # log-like
        o.append(f'<rect class="r grow" style="animation-delay:{i*.15:.2f}s" x="{x}" y="{y+154-bh:.0f}" width="32" height="{bh:.0f}"/>')
        o.append(text(x+16, y+148-bh, v, "w b", 10, 'text-anchor="middle"') + text(x+16, y+170, label, "g", 9, 'text-anchor="middle"'))
    o.append(card(y, 180, "languages", 376, 348))
    total = sum(sizes.values()) or 1
    colors = ["#ff2e2e", "#ece4e4", "#a83232", "#6b2a2a", "#4a3a3a"]
    for i, l in enumerate(ranked[:5]):
        yy = y + 48 + i * 25
        p = sizes[l] / total
        o.append(text(394, yy+8, l, "w") + f'<rect x="478" y="{yy}" width="190" height="9" fill="#1c0d0d"/>'
                 f'<rect class="wide" style="animation-delay:{i*.15:.2f}s" x="478" y="{yy}" width="{max(2,190*p):.0f}" height="9" fill="{colors[i]}"/>'
                 + text(706, yy+8, f"{p:.0%}", "g", 10, 'text-anchor="end"'))
    y += 194

    # heatmap + streak
    o.append(card(y, 138, "activity"))
    for wi, w in enumerate(cal["weeks"][-53:]):
        for d in w["contributionDays"]:
            row = (date.fromisoformat(d["date"]).weekday() + 1) % 7
            n = d["contributionCount"]
            fill = "#1b0b0b" if n == 0 else "#7c1a1a" if n < 3 else "#c51f1f" if n < 6 else "#ff3b3b"
            o.append(f'<rect class="in" style="animation-delay:{wi*.025:.2f}s" x="{54+wi*9}" y="{y+52+row*10}" width="7" height="7" fill="{fill}"/>')
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    cur = 0
    past = days[:-1] if days and not days[-1]["contributionCount"] else days
    for d in reversed(past):
        if not d["contributionCount"]: break
        cur += 1
    for i, (v, label) in enumerate([(cal["totalContributions"], "last year"), (f"{cur} days", "current streak"), (f"{best} days", "longest streak")]):
        o.append(text(560, y+40+i*34, v, "w b", 14) + text(560, y+52+i*34, label, "g", 9))
    y += 152

    # projects (grows automatically)
    shown = repos[:CFG["max_projects"]]
    h = 46 + 108 * ((len(shown) + 1) // 2)
    o.append(card(y, h, "projects"))
    for i, r in enumerate(shown):
        x, yy = 52 + (i % 2) * 334, y + 40 + (i // 2) * 108
        o.append(f'<g class="in" style="animation-delay:{i*.15:.2f}s"><rect class="chip glow" style="animation-delay:{i*1.2:.1f}s" x="{x}" y="{yy}" width="322" height="98" rx="6"/>')
        o.append(text(x+16, yy+24, short(r["name"], 34), "w b", 12))
        for j, l in enumerate(textwrap.wrap(r["description"] or "No description yet.", 46, max_lines=2, placeholder=" …")):
            o.append(text(x+16, yy+46+j*14, l))
        lang = (r["primaryLanguage"] or {}).get("name", "")
        o.append(f'<circle class="r" cx="{x+19}" cy="{yy+82}" r="3"/>' + text(x+28, yy+86, lang, "w", 9.5)
                 + text(x+306, yy+86, f'★ {r["stargazerCount"]}', "g", 9.5, 'text-anchor="end"') + '</g>')
    y += h + 14

    # terminal footer
    o.append(f'<rect class="card" x="36" y="{y}" width="688" height="72" rx="8"/>' + text(54, y+24, "$ git push origin main", "w b", 11))
    for i in range(40):
        o.append(f'<rect class="r load" style="animation-delay:{i*.06:.2f}s" x="{54+i*10}" y="{y+38}" width="8" height="7"/>')
    o.append(text(470, y+45, f"updated {TODAY}", "g") + text(54, y+62, f'since {CFG["since"]}', "g", 9))
    height = y + 108

    css = """
text{font-family:'JetBrains Mono','Fira Code',Consolas,monospace}
.card{fill:#0e0707;stroke:#2d1414}.chip{fill:#140a0a;stroke:#2d1414}
.r{fill:#e62222}.w{fill:#ececec}.g{fill:#8a7e7e}.b{font-weight:700}
.px,.in{animation:fade .5s both}
.blink{animation:blink 1.1s steps(1) infinite}
.bob{animation:bob 1.4s steps(2) infinite}
.scan{opacity:.55;animation:scan 3s linear infinite}
@keyframes scan{50%{transform:translateY(129px)}}
.float{opacity:.25;animation:float 6s ease-in-out infinite}
.type{animation:type 2.5s steps(32) 1.2s both}
.draw{stroke-dasharray:1;animation:draw 1.5s .5s both}
.grow,.wide{transform-box:fill-box;transform-origin:left bottom}
.grow{animation:grow 1s ease-out both}.wide{animation:wide 1.2s ease-out both}
.glow{animation:glow 4.8s infinite}
.load{animation:load 4s steps(1) infinite both}
@keyframes fade{from{opacity:0}}
@keyframes blink{50%{opacity:0}}
@keyframes bob{50%{transform:translateY(-6px)}}
@keyframes float{50%{transform:translateY(-14px);opacity:.7}}
@keyframes type{from{width:0}}
@keyframes draw{from{stroke-dashoffset:1}}
@keyframes grow{from{transform:scaleY(0)}}
@keyframes wide{from{transform:scaleX(0)}}
@keyframes glow{15%{stroke:#e62222}30%{stroke:#2d1414}}
@keyframes load{0%{opacity:.15}5%,85%{opacity:1}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}" viewBox="0 0 760 {height}">'
            f'<style>{css}</style><rect width="760" height="{height}" fill="#0b0d0c"/>{"".join(o)}</svg>')

svg = build(demo() if "--demo" in sys.argv else fetch())
open("profile.svg", "w", encoding="utf-8").write(svg)
