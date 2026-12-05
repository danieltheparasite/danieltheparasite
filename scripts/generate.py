#!/usr/bin/env python3
"""Builds assets/profile.svg. With GITHUB_TOKEN set it pulls live data first.
Standard library only."""
import base64, datetime as dt, json, os, re, sys, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "data.json"
OUT = ROOT / "assets" / "profile.svg"
USER = os.environ.get("PROFILE_USER") or "danieltheparasite"

# ---------------------------------------------------------------- live data
QUERY = """query($login:String!){user(login:$login){
 login name bio avatarUrl(size:240) followers{totalCount}
 contributionsCollection{totalCommitContributions totalPullRequestContributions
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}
 repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
  totalCount nodes{name description pushedAt stargazerCount primaryLanguage{name}
   languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}
   defaultBranchRef{target{... on Commit{messageHeadline committedDate}}}}}}}"""

def fetch(token):
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": USER})
    res = json.load(urllib.request.urlopen(req, timeout=30))
    if res.get("errors"):
        sys.exit(f"GitHub API error: {res['errors']}")
    u = res["data"]["user"]
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    tail = days[:-1] if days and not days[-1]["contributionCount"] else days
    streak = 0
    for d in reversed(tail):
        if not d["contributionCount"]:
            break
        streak += 1
    levels = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    # the profile repo itself is skipped, otherwise the bot's commits show up as activity
    nodes = [r for r in u["repositories"]["nodes"] if r["name"].lower() != USER.lower()]
    share, counted = {}, 0
    for r in nodes:  # every repo gets equal weight
        total = sum(e["size"] for e in r["languages"]["edges"])
        if total:
            counted += 1
            for e in r["languages"]["edges"]:
                share[e["node"]["name"]] = share.get(e["node"]["name"], 0) + e["size"] / total
    langs = [[k, round(100 * v / counted)] for k, v in sorted(share.items(), key=lambda x: -x[1])[:5]]
    log = []
    for r in nodes:
        c = (r["defaultBranchRef"] or {}).get("target")
        if c:
            log.append([c["committedDate"][:10], r["name"], c["messageHeadline"]])
    with urllib.request.urlopen(u["avatarUrl"], timeout=30) as a:
        avatar = f"data:{a.headers.get_content_type()};base64," + base64.b64encode(a.read()).decode()
    return {"seed": False, "synced": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "login": u["login"], "name": u["name"] or u["login"], "bio": u["bio"] or "",
        "followers": u["followers"]["totalCount"], "repo_count": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in nodes), "contributions": cal["totalContributions"],
        "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
        "streak": streak, "best": best, "active_days": sum(1 for d in days if d["contributionCount"]),
        "languages": langs,
        "repos": [{"name": r["name"], "desc": r["description"] or "", "lang": (r["primaryLanguage"] or {}).get("name", ""),
                   "stars": r["stargazerCount"], "pushed": r["pushedAt"][:10]} for r in nodes[:6]],
        "log": sorted(log, reverse=True)[:5],
        "weeks": [[levels[d["contributionLevel"]] for d in w["contributionDays"]] for w in cal["weeks"]][-53:],
        "avatar": avatar}

# ---------------------------------------------------------------- drawing
W, H, T = 900, 1356, 45.0  # width, height, seconds per build loop
RED, HOT, DIM, INK, MUTED, BG, PANEL = "#ff2a3c", "#ff6b75", "#5c121b", "#f4e9ea", "#b08489", "#070405", "#0e0709"
HEAT = ["#1a0b0e", "#4d0f18", "#8a1422", "#c91c2d", "#ff3b4c"]
CSS, CACHE = [], {}

def pc(t):
    return f"{max(0, min(100, t / T * 100)):.3f}%"

def anim(frames, extra="", timing="linear"):
    """Register a looping keyframe animation and return its class name."""
    key = (frames, extra, timing)
    if key not in CACHE:
        n = f"a{len(CACHE)}"
        CACHE[key] = n
        CSS.append(f"@keyframes {n}{{{frames}}}.{n}{{animation:{n} {T}s {timing} infinite;{extra}}}")
    return CACHE[key]

def show(t, fade=0.2):
    """Hidden until t, then stays until the loop resets."""
    return anim(f"0%,{pc(t)}{{opacity:0}}{pc(t+fade)},{pc(T-1.4)}{{opacity:1}}{pc(T-1.25)}{{opacity:.15}}"
                f"{pc(T-1.1)}{{opacity:.8}}{pc(T-.7)},100%{{opacity:0}}")

def clean(s):
    return escape(re.sub(r"[^\x20-\x7e -⿿]", "", str(s)))

def cut(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"

def text(x, y, s, size=13, fill=INK, t=None, extra=""):
    el = f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" {extra}>{clean(s)}</text>'
    return el if t is None else f'<g class="{show(t)}">{el}</g>'

CLIPS = []
def typed(x, y, s, t, size=13, fill=INK, speed=45, extra=""):
    """Terminal typing effect via a stepped clip rectangle."""
    n = max(1, len(s)); dur = n / speed; cid = f"c{len(CLIPS)}"; w = int(n * size * .66) + 8
    k = anim(f"0%,{pc(t)}{{transform:scaleX(0);animation-timing-function:steps({n})}}"
             f"{pc(t+dur)},{pc(T-.7)}{{transform:scaleX(1)}}{pc(T-.6)},100%{{transform:scaleX(0)}}",
             f"transform-origin:{x}px 0;")
    CLIPS.append(f'<clipPath id="{cid}"><rect class="{k}" x="{x}" y="{y-size-2}" width="{w}" height="{size+8}"/></clipPath>')
    return f'<g clip-path="url(#{cid})">{text(x, y, s, size, fill, extra=extra)}</g>'

def corners(x, y, w, h, l=10, color=RED):
    return (f'<path d="M{x} {y+l}V{y}H{x+l}M{x+w-l} {y}H{x+w}V{y+l}M{x+w} {y+h-l}V{y+h}H{x+w-l}'
            f'M{x+l} {y+h}H{x}V{y+h-l}" fill="none" stroke="{color}" stroke-width="2"/>')

# panel: (x, y, w, h, title, tag, agent, start, duration)
PANELS = {
 "cam":   (20, 148, 300, 270, "CAM-01 // SUBJECT FEED", "", 0, 2.6, 1.3),
 "dos":   (332, 148, 548, 270, "SUBJECT DOSSIER", "FILE 001", 1, 3.2, 1.4),
 "tel":   (20, 430, 860, 90, "TELEMETRY", "LAST 365 DAYS", 2, 5.0, 1.2),
 "repo":  (20, 532, 860, 200, "TRACKED ASSETS", "RECENTLY PUSHED", 0, 6.4, 1.5),
 "lang":  (20, 744, 540, 220, "SIGNAL ANALYSIS", "LANGUAGE MIX", 3, 7.4, 1.4),
 "radar": (572, 744, 308, 220, "PERIMETER SWEEP", "REPOS", 1, 8.6, 1.2),
 "heat":  (20, 976, 860, 160, "ACTIVITY SURVEILLANCE", "53 WEEKS", 2, 9.6, 1.5),
 "log":   (20, 1148, 860, 160, "INTERCEPT LOG", "LATEST COMMITS", 4, 10.8, 1.4),
}
AGENTS = [("architect", "#ff2a3c"), ("scout", "#ffffff"), ("scraper", "#ff8a3d"),
          ("painter", "#ff5fa2"), ("auditor", "#ffc247")]

def ready(k):
    return PANELS[k][7] + PANELS[k][8]

def panel(k):
    x, y, w, h, title, tag, agent, t, d = PANELS[k]
    color = AGENTS[agent][1]
    grow = anim(f"0%,{pc(t)}{{transform:scale(0);opacity:0}}{pc(t+.01)}{{transform:scale(0);opacity:1}}"
                f"{pc(t+d)},{pc(T-1.4)}{{transform:scale(1);opacity:1}}{pc(T-.7)},100%{{transform:scale(1);opacity:0}}",
                f"transform-origin:{x}px {y}px;")
    sel = anim(f"0%,{pc(t)}{{opacity:0}}{pc(t+.05)},{pc(t+d)}{{opacity:1}}{pc(t+d+.5)},100%{{opacity:0}}")
    size = anim(f"0%,{pc(t)}{{transform:scale(0)}}{pc(t+d)},100%{{transform:scale(1)}}", f"transform-origin:{x}px {y}px;")
    out = (f'<g class="{grow}"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{PANEL}" stroke="{DIM}"/>'
           f'{corners(x, y, w, h)}</g>')
    out += (f'<g class="{sel}" opacity="0"><rect class="{size}" x="{x-3}" y="{y-3}" width="{w+6}" height="{h+6}" fill="{color}" '
            f'fill-opacity=".06" stroke="{color}" stroke-dasharray="6 4" vector-effect="non-scaling-stroke"/></g>')
    out += typed(x + 14, y + 22, "▌" + title, t + d, 13, RED, extra='font-weight="700" letter-spacing="1"')
    if tag:
        out += text(x + w - 14, y + 22, tag, 11, MUTED, t + d, 'text-anchor="end" letter-spacing="1"')
    return out

def cursor(i):
    name, color = AGENTS[i]
    home = [(-60, 300), (960, 200), (-60, 900), (960, 800), (450, 1400)][i]
    pts = [(0, *home, "ease-in-out")]
    mine = sorted((p for p in PANELS.values() if p[6] == i), key=lambda p: p[7])
    for x, y, w, h, *_, t, d in mine:
        pts.append((max(pts[-1][0] + .1, t - 1.4), pts[-1][1], pts[-1][2], "ease-in-out"))
        pts.append((t, x, y, "linear"))
        pts.append((t + d, x + w, y + h, "ease-in-out"))
    # after building: patrol the panels this agent owns, then leave
    x, y, w, h = mine[-1][:4]
    t = 15.0 + i * .35
    for j, (fx, fy) in enumerate([(.7, .5), (.35, .75), (.8, .3), (.5, .6), (.75, .8), (.3, .4), (.65, .55)]):
        p = mine[j % len(mine)]
        pts.append((t, p[0] + p[2] * fx - i * 8, p[1] + p[3] * fy, "ease-in-out"))
        t += 3.8
    pts += [(T - 1.5, pts[-1][1], pts[-1][2], "ease-in"), (T, *home, "linear")]
    frames = "".join(f"{pc(a)}{{transform:translate({b:.0f}px,{c:.0f}px);animation-timing-function:{e}}}" for a, b, c, e in pts)
    k = anim(frames)
    lw = len(name) * 7 + 14
    # flip the name tag to the left of the pointer near the right edge
    lx = anim("".join(f"{pc(a)}{{transform:translate({-lw+6 if b > 770 else 12}px,20px)}}" for a, b, c, e in pts))
    return (f'<g class="cur {k}" opacity="1" transform="translate(-100,-100)">'
            f'<path d="M0 0L0 18L5 13.5L8.5 21L12 19.4L8.6 12.2L15 12Z" fill="{color}" stroke="#000" stroke-width="1.2"/>'
            f'<g class="{lx}" style="transform:translate(12px,20px)"><rect width="{lw}" height="17" rx="3" fill="{color}"/>'
            f'<text x="7" y="12.5" font-size="11" font-weight="700" fill="#000">{name}</text></g></g>')

def build(D):
    CSS.clear(); CACHE.clear(); CLIPS.clear()
    s = []
    # header bar and progress
    s.append(f'<rect width="{W}" height="44" fill="#14090b"/>'
             + "".join(f'<circle cx="{24+i*18}" cy="22" r="5" fill="{c}"/>' for i, c in enumerate([RED, DIM, DIM])))
    s.append(text(86, 27, f"{D['login']}@watchtower: ~/README.md", 13, MUTED))
    s.append(f'<g class="blink"><circle cx="826" cy="22" r="6" fill="{RED}"/></g>' + text(840, 27, "REC", 13, RED, extra='font-weight="700"'))
    fill = anim(f"0%,{pc(.4)}{{transform:scaleX(0)}}{pc(12.4)},{pc(T-.7)}{{transform:scaleX(1)}}{pc(T-.6)},100%{{transform:scaleX(0)}}",
                f"transform-origin:0 0;")
    s.append(f'<rect y="44" width="{W}" height="3" fill="{DIM}"/><rect class="{fill}" y="44" width="{W}" height="3" fill="{RED}"/>')
    busy = anim(f"0%,{pc(.4)}{{opacity:0}}{pc(.5)},{pc(12.4)}{{opacity:1}}{pc(12.5)},100%{{opacity:0}}")
    label = text(780, 27, "SWARM BUILDING ▮▮▯", 12, HOT, extra='text-anchor="end"')
    s.append(f'<g class="{busy}" opacity="0">{label}</g>')
    s.append(text(780, 27, "BUILD COMPLETE · MONITORING", 12, INK, 12.5, 'text-anchor="end"'))
    # boot log
    boot = [("$ ./deploy-swarm --agents 5 --target README.md", INK, .4),
            ("[ok] architect · scout · scraper · painter · auditor online", MUTED, 1.2),
            (f"[ok] uplink established: github.com/{D['login']}", MUTED, 2.0),
            ("[!!] subject located. compiling dossier...", RED, 2.7)]
    for i, (line, c, t) in enumerate(boot):
        s.append(typed(24, 74 + i * 19, line, t, 13, c, 60))
    s += [panel(k) for k in PANELS]

    # camera feed
    t = ready("cam")
    s.append(f'<g class="{show(t, .8)}"><image href="{D["avatar"]}" x="52" y="182" width="236" height="204" '
             f'preserveAspectRatio="xMidYMid slice" filter="url(#redcam)"/>'
             f'<rect x="52" y="182" width="236" height="204" fill="url(#scan)"/>'
             f'<rect class="sweep" x="52" y="182" width="236" height="2" fill="{HOT}" opacity=".7"/></g>')
    lock = anim(f"0%,{pc(t+.6)}{{transform:scale(1.7);opacity:0}}{pc(t+1.4)}{{transform:scale(.94);opacity:1}}"
                f"{pc(t+1.7)},{pc(T-1.4)}{{transform:scale(1);opacity:1}}{pc(T-.7)},100%{{opacity:0}}",
                "transform-origin:170px 280px;")
    s.append(f'<g class="{lock}">{corners(112, 218, 116, 128, 20)}'
             f'<path d="M170 206v14M170 344v14M100 282h14M226 282h14" stroke="{RED}"/></g>')
    s.append(text(52, 403, "● FACE LOCK: SUBJECT IDENTIFIED", 11, RED, t + 1.7))

    # dossier
    t = ready("dos")
    s.append(typed(352, 212, D["name"].upper(), t + .2, 28, INK, 22, 'font-weight="800" letter-spacing="1"'))
    s.append(text(352, 234, "@" + D["login"], 14, RED, t + .8))
    words, lines = f'"{D["bio"] or "no transmission on record"}"'.split(), [""]
    for w in words:
        if len(lines[-1]) + len(w) > 60:
            lines.append("")
        lines[-1] = (lines[-1] + " " + w).strip()
    for i, line in enumerate(lines[:2]):
        s.append(typed(352, 260 + i * 18, line, t + 1 + i * .8, 13, MUTED, 70))
    top = ", ".join(l for l, _ in D["languages"][:4])
    rows = [("STATUS", "BUILDING | LEARNING | SHIPPING"), ("LAST TARGET", D["repos"][0]["name"] if D["repos"] else "-"),
            ("LANGUAGES", top), ("ASSETS", f"{D['repo_count']} repositories · {D['stars']} stars"),
            ("FOLLOWERS", f"{D['followers']}")]
    for i, (k, v) in enumerate(rows):
        y, at = 308 + i * 23, t + 1.6 + i * .3
        s.append(text(352, y, k, 12, MUTED, at) + f'<path class="{show(at)}" d="M450 {y-4}H474" stroke="{DIM}" stroke-dasharray="2 3"/>')
        s.append(typed(484, y, cut(v, 48), at + .1, 13, INK, 60))

    # telemetry
    t = ready("tel")
    stats = [("CONTRIBUTIONS", D["contributions"]), ("COMMITS", D["commits"]), ("PULL REQUESTS", D["prs"]),
             ("CURRENT STREAK", f"{D['streak']}d"), ("BEST STREAK", f"{D['best']}d")]
    for i, (k, v) in enumerate(stats):
        x = 34 + i * 170
        s.append(text(x, 489, v, 30, INK if i else HOT, t + .2 + i * .2, 'font-weight="800"'))
        s.append(text(x, 509, k, 11, MUTED, t + .3 + i * .2, 'letter-spacing="1"'))

    # repositories
    t = ready("repo")
    for i, r in enumerate(D["repos"][:6]):
        y, at = 576 + i * 28, t + .2 + i * .25
        s.append(text(34, y, f"TGT-{i+1:02d}", 12, RED, at))
        s.append(typed(100, y, cut(r["name"], 27), at, 13, INK, 55, 'font-weight="700"'))
        s.append(text(338, y, cut(r["desc"] or "no description on file", 48), 12, MUTED, at + .3))
        s.append(text(760, y, cut(r["lang"] or "-", 11), 12, HOT, at + .4))
        s.append(text(866, y, f"★{r['stars']}", 12, INK, at + .4, 'text-anchor="end"'))
        if i < 5:
            s.append(f'<path class="{show(at)}" d="M34 {y+9}H866" stroke="{DIM}" opacity=".5"/>')

    # languages
    t = ready("lang")
    peak = max([p for _, p in D["languages"]] or [1]) or 1
    for i, (lang, p) in enumerate(D["languages"][:5]):
        y, at = 794 + i * 34, t + .2 + i * .25
        s.append(text(34, y, cut(lang, 12), 13, INK, at))
        n = max(1, round(p / peak * 30))
        for j in range(30):
            c = (RED if i == 0 else HEAT[3] if i < 3 else HEAT[2]) if j < n else HEAT[0]
            s.append(f'<rect class="{show(at + j*.03)}" x="{140+j*12}" y="{y-12}" width="9" height="14" fill="{c}"/>')
        s.append(text(546, y, f"{p}%", 13, HOT, at + .9, 'text-anchor="end"'))

    # radar
    t, cx, cy = ready("radar"), 726, 862
    g = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{DIM}"/>' for r in (28, 56, 84))
    g += f'<path d="M{cx-84} {cy}h168M{cx} {cy-84}v168" stroke="{DIM}"/>'
    g += (f'<g class="spin"><path d="M{cx} {cy}L{cx} {cy-84}A84 84 0 0 1 {cx+59.4} {cy-59.4}Z" fill="{RED}" opacity=".22"/>'
          f'<path d="M{cx} {cy}L{cx+59.4} {cy-59.4}" stroke="{HOT}" stroke-width="2"/></g>')
    for i, (dx, dy) in enumerate([(30, -42), (-48, -20), (55, 28), (-22, 50), (8, 22), (-40, 24)][:len(D["repos"])]):
        g += (f'<circle class="blink" style="animation-delay:{i*.23:.2f}s" cx="{cx+dx}" cy="{cy+dy}" r="3.5" fill="{HOT}"/>'
              f'<text x="{cx+dx+6}" y="{cy+dy+4}" font-size="9" fill="{MUTED}">{i+1:02d}</text>')
    s.append(f'<g class="{show(t, .8)}">{g}</g>')

    # heatmap
    t = ready("heat")
    for c, week in enumerate(D["weeks"][-53:]):
        cells = "".join(f'<rect x="{53+c*15}" y="{1008+r*15}" width="12" height="12" rx="2" fill="{HEAT[v]}"/>' for r, v in enumerate(week))
        s.append(f'<g class="{show(t + c*.035)}">{cells}</g>')
    s.append(f'<g class="{show(t+2)}"><rect class="hscan" x="53" y="1004" width="2" height="112" fill="{HOT}" opacity=".8"/></g>')
    s.append(text(450, 1127, f"{D['contributions']} contributions · {D['active_days']} active days", 11, MUTED, t + 2, 'text-anchor="middle"'))

    # commit log
    t = ready("log")
    for i, (date, repo, msg) in enumerate(D["log"][:5]):
        at = t + .2 + i * .45
        line = f"[{date or 'seed'}] {cut(repo, 30)} :: {msg}"
        s.append(typed(34, 1192 + i * 22, cut(line, 100), at, 13, INK if i == 0 else MUTED, 75))
    cur_y = 1192 + len(D["log"][:5]) * 22
    s.append(f'<g class="{show(t+3)}"><rect class="blink" x="34" y="{cur_y-12}" width="8" height="15" fill="{RED}"/></g>')

    stamp = "SEED SNAPSHOT · AWAITING FIRST LIVE SYNC" if D["seed"] else f"DATA LAST CHANGED {D['synced']}"
    s.append(text(20, 1338, stamp, 11, MUTED, 12.6))
    s.append(text(880, 1338, "YOU ARE VIEWING THE SUBJECT. THE SUBJECT IS BUILDING.", 11, RED, 13, 'text-anchor="end"'))
    s += [cursor(i) for i in range(len(AGENTS))]

    static = """
.blink{animation:blink 1.2s steps(1) infinite}@keyframes blink{50%{opacity:.15}}
.sweep{animation:sweep 3.2s linear infinite}@keyframes sweep{to{transform:translateY(202px)}}
.hscan{animation:hscan 7s linear infinite}@keyframes hscan{to{transform:translateX(793px)}}
.spin{transform-origin:726px 862px;animation:spin 4s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
"""
    reduce = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.cur{display:none}}"
    alt = f"{D['name']} surveillance terminal: {D['contributions']} contributions, {D['commits']} commits, {D['repo_count']} repositories"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,\'DejaVu Sans Mono\',monospace">'
        f'<title>{clean(alt)}</title><style>{static}{"".join(CSS)}{reduce}</style><defs>'
        f'<pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1.4" fill="#000" opacity=".35"/></pattern>'
        f'<pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M30 0H0V30" fill="none" stroke="{RED}" stroke-opacity=".07"/></pattern>'
        # greyscale, then push everything into red
        f'<filter id="redcam" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="'
        f'.36 .72 .12 0 0  .05 .10 .02 0 0  .07 .14 .03 0 0  0 0 0 1 0"/></filter>{"".join(CLIPS)}</defs>'
        f'<rect width="{W}" height="{H}" rx="10" fill="{BG}"/><rect width="{W}" height="{H}" fill="url(#grid)"/>'
        + "".join(s) + f'<rect width="{W}" height="{H}" fill="url(#scan)" opacity=".35" pointer-events="none"/></svg>')

def main():
    old = json.loads(DATA.read_text()) if DATA.exists() else None
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        D = fetch(token)
        # keep the old timestamp when nothing else changed, so no empty commits
        if old and {**old, "synced": None} == {**D, "synced": None}:
            D = old
        DATA.parent.mkdir(exist_ok=True)
        DATA.write_text(json.dumps(D))
    elif old:
        D = old
    else:
        sys.exit("Set GITHUB_TOKEN or provide data/data.json")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build(D), encoding="utf-8")
    readme = ROOT / "README.md"
    if readme.exists():
        links = " · ".join(f"[{r['name']}](https://github.com/{D['login']}/{r['name']})" for r in D["repos"])
        readme.write_text(re.sub(r"(<!--repos-->).*?(<!--/repos-->)", lambda m: f"{m[1]}\n{links}\n{m[2]}",
                                 readme.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size // 1024} KB)")

if __name__ == "__main__":
    main()
