#!/usr/bin/env python3
"""Builds assets/profile.svg. With GITHUB_TOKEN set it pulls live data first.
Standard library only."""
import base64, datetime as dt, json, math, os, random, re, sys, urllib.request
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
  totalCount nodes{name description createdAt pushedAt stargazerCount primaryLanguage{name}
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
    fresh = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=14)).strftime("%Y-%m-%d")
    return {"seed": False, "synced": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "login": u["login"], "name": u["name"] or u["login"], "bio": u["bio"] or "",
        "followers": u["followers"]["totalCount"], "repo_count": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in nodes), "contributions": cal["totalContributions"],
        "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
        "streak": streak, "best": best, "active_days": sum(1 for d in days if d["contributionCount"]),
        "languages": langs,
        "repos": [{"name": r["name"], "desc": r["description"] or "", "lang": (r["primaryLanguage"] or {}).get("name", ""),
                   "stars": r["stargazerCount"], "new": r["createdAt"][:10] >= fresh} for r in nodes],
        "log": sorted(log, reverse=True)[:5],
        "weeks": [[levels[d["contributionLevel"]] for d in w["contributionDays"]] for w in cal["weeks"]][-53:],
        "avatar": avatar}

# ---------------------------------------------------------------- drawing
W, T = 900, 45.0          # width, seconds per build loop
CW = 7.8                  # forced width of one 13px character cell
MAX_ROWS = 40             # repos listed before "+N more"
RED, HOT, DIM, INK, MUTED, BG = "#ff0a22", "#ff5c68", "#63000c", "#ffe9ea", "#b3626a", "#000000"
HEAT = ["#3a050a", "#7a0a14", "#b30d1c", "#e60f24", "#ff6b75"]
CODE = "{}[]()<>;:=+-*/&|!?#$%^~_01234567890xXabcdef"
AGENTS = [("architect", "#ff0a22"), ("scout", "#ffffff"), ("scraper", "#ff7a1a"),
          ("painter", "#ff3d8b"), ("auditor", "#ffb000")]
CSS, CACHE, CLIPS = [], {}, []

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

def show(t):
    """Hard cut in at t, stutter out when the loop resets. No soft fades."""
    return anim(f"0%,{pc(t)}{{opacity:0}}{pc(t+.01)},{pc(T-1.2)}{{opacity:1}}{pc(T-1.19)},{pc(T-1.05)}{{opacity:0}}"
                f"{pc(T-1.04)},{pc(T-.8)}{{opacity:1}}{pc(T-.79)},100%{{opacity:0}}")

def between(a, b):
    return anim(f"0%,{pc(a)}{{opacity:0}}{pc(a+.01)},{pc(b)}{{opacity:1}}{pc(b+.01)},100%{{opacity:0}}")

def clean(s):
    return escape(re.sub(r"[^\x20-\x7e -⿿]", "", str(s)))

def cut(s, n):
    return s if len(s) <= n else s[:n - 2].rstrip() + ".."

def text(x, y, s, size=13, fill=INK, t=None, extra=""):
    el = f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" xml:space="preserve" {extra}>{clean(s)}</text>'
    return el if t is None else f'<g class="{show(t)}">{el}</g>'

def mono(x, y, s, fill=INK, t=None, size=13, extra=""):
    """Text locked to a character grid, so ASCII art lines up in any font."""
    if not s:
        return ""
    return text(x, y, s, size, fill, t, f'textLength="{len(s)*size*.6:.1f}" lengthAdjust="spacingAndGlyphs" {extra}')

def stepped(x, y, w, h, n, t, dur):
    """Clip rect that opens left to right in n hard steps."""
    cid = f"c{len(CLIPS)}"
    k = anim(f"0%,{pc(t)}{{transform:scaleX(0);animation-timing-function:steps({n})}}"
             f"{pc(t+dur)},{pc(T-.8)}{{transform:scaleX(1)}}{pc(T-.79)},100%{{transform:scaleX(0)}}",
             f"transform-origin:{x}px 0;")
    CLIPS.append(f'<clipPath id="{cid}"><rect class="{k}" x="{x}" y="{y}" width="{w:.1f}" height="{h}"/></clipPath>')
    return cid

def typed(x, y, s, t, size=13, fill=INK, speed=60, extra=""):
    n = max(1, len(s))
    cid = stepped(x, y - size - 2, n * size * .66 + 8, size + 8, n, t, n / speed)
    return f'<g clip-path="url(#{cid})">{text(x, y, s, size, fill, extra=extra)}</g>'

def codebar(x, y, cells, pct, t, dur, color=RED, seed=0, label=True):
    """[random code...    ] bar: code pours in up to pct, scrambling at the write head."""
    rnd = random.Random(seed)
    n = min(cells, max(1 if pct else 0, round(pct / 100 * cells)))
    code = "".join(rnd.choice(CODE) for _ in range(n))
    out = mono(x, y, "[", MUTED, t) + mono(x + (cells + 1) * CW, y, "]", MUTED, t)
    out += mono(x + CW, y, "." * cells, DIM, t)
    if n:
        w = n * CW
        cid = stepped(x + CW, y - 13, w, 18, n, t, dur)
        out += f'<g clip-path="url(#{cid})"><g class="{show(t)}">{mono(x + CW, y, code, color)}</g></g>'
        # three alternating junk glyphs ride the leading edge while writing
        head = anim(f"0%,{pc(t)}{{transform:translateX(0);animation-timing-function:steps({n})}}"
                    f"{pc(t+dur)},100%{{transform:translateX({w - CW:.1f}px)}}")
        junk = "".join(f'<g class="j j{i}">{mono(x + CW, y, rnd.choice("#@%&$"), INK)}</g>' for i in range(3))
        out += (f'<g class="{between(t, t + dur)}" opacity="0"><g class="{head}">'
                f'<rect x="{x + CW}" y="{y - 12}" width="{CW}" height="16" fill="{BG}"/>{junk}</g></g>')
    if label:
        lx, steps = x + (cells + 3) * CW, 8
        for i in range(steps):
            a = t + dur * i / steps
            out += f'<g class="{between(a, a + dur / steps - .01)}" opacity="0">{mono(lx, y, f"{round(pct*i/steps):>3}%", HOT)}</g>'
        out += mono(lx, y, f"{pct:>3}%", HOT, t + dur)
    return out

def frame(x, y, w, h, title, tag, t, d, color):
    """ASCII box that gets dragged open by a cursor."""
    cols = int(w // CW)
    head = f"+--[ {title} ]"
    end = f"[ {tag} ]--+" if tag else "+"
    top = head + "-" * max(1, cols - len(head) - len(end)) + end
    art = mono(x, y + 10, top, RED, extra='font-weight="700"')
    art += mono(x, y + h - 2, "+" + "-" * (cols - 2) + "+", RED)
    for yy in range(int(y + 26), int(y + h - 8), 14):
        art += mono(x, yy, "|", DIM) + mono(x + (cols - 1) * CW, yy, "|", DIM)
    origin = f"transform-origin:{x}px {y}px;"
    grow = anim(f"0%,{pc(t)}{{transform:scale(0)}}{pc(t+d)},100%{{transform:scale(1)}}", origin)
    cid = f"c{len(CLIPS)}"
    CLIPS.append(f'<clipPath id="{cid}"><rect class="{grow}" x="{x}" y="{y-4}" width="{w}" height="{h+8}"/></clipPath>')
    sel = between(t, t + d)
    return (f'<g class="{show(t)}"><g clip-path="url(#{cid})">{art}</g></g>'
            f'<g class="{sel}" opacity="0"><rect class="{grow}" x="{x}" y="{y}" width="{w}" height="{h}" fill="none" '
            f'stroke="{color}" stroke-dasharray="4 4" vector-effect="non-scaling-stroke"/></g>')

def cursor(i, P, H):
    name, color = AGENTS[i]
    home = [(-60, 300), (960, 200), (-60, H * .7), (960, H * .6), (450, H + 40)][i]
    pts = [(0, *home)]
    mine = sorted((p for p in P.values() if p[6] == i), key=lambda p: p[7])
    for x, y, w, h, *_, t, d in mine:
        pts += [(max(pts[-1][0] + .1, t - 1.1), pts[-1][1], pts[-1][2]), (t, x, y), (t + d, x + w, y + h)]
    t = 15.0 + i * .35
    for j, (fx, fy) in enumerate([(.7, .5), (.35, .75), (.8, .3), (.5, .6), (.75, .8), (.3, .4), (.65, .55)]):
        p = mine[j % len(mine)]
        pts.append((t, p[0] + p[2] * fx - i * 8, p[1] + p[3] * fy))
        t += 3.8
    pts += [(T - 1.4, pts[-1][1], pts[-1][2]), (T, *home)]
    move = anim("".join(f"{pc(a)}{{transform:translate({b:.0f}px,{c:.0f}px)}}" for a, b, c in pts))
    tag = f"[{name}]"
    lw = len(tag) * 6.6 + 6
    flip = anim("".join(f"{pc(a)}{{transform:translate({-lw+4 if b > 760 else 12:.0f}px,19px)}}" for a, b, c in pts))
    return (f'<g class="cur {move}" transform="translate(-100,-100)">'
            f'<path d="M0 0V18L5 13H13Z" fill="{color}" stroke="#000"/>'
            f'<g class="{flip}" style="transform:translate(12px,19px)"><rect width="{lw:.0f}" height="15" fill="{color}"/>'
            f'{mono(3, 11, tag, "#000", size=11, extra='font-weight="700"')}</g></g>')

def build(D):
    CSS.clear(); CACHE.clear(); CLIPS.clear()
    repos = D["repos"]
    listed = repos[:MAX_ROWS]
    unlisted = max(0, D["repo_count"] - len(listed)) if (D["seed"] or len(repos) > MAX_ROWS) else 0
    repo_h = 36 + 21 * (len(listed) + (1 if unlisted else 0))
    y_lang = 608 + repo_h + 14
    y_heat = y_lang + 226
    y_log = y_heat + 180
    H = y_log + 150 + 40
    # name: (x, y, w, h, title, tag, agent, start, duration)
    P = {
     "cam":   (20, 184, 328, 300, "CAM-01", "LIVE", 0, 2.4, 1.2),
     "dos":   (362, 184, 518, 300, "SUBJECT DOSSIER", "FILE 001", 1, 3.0, 1.3),
     "tel":   (20, 498, 860, 96, "TELEMETRY", "LAST 365 DAYS", 2, 4.8, 1.1),
     "repo":  (20, 608, 860, repo_h, "TRACKED ASSETS", f"{D['repo_count']} PUBLIC REPOS", 0, 6.0, 1.5),
     "lang":  (20, y_lang, 560, 212, "SIGNAL ANALYSIS", "LANGUAGE MIX", 3, 7.2, 1.3),
     "radar": (594, y_lang, 286, 212, "SWEEP", "REPOS", 1, 8.4, 1.1),
     "heat":  (20, y_heat, 860, 166, "ACTIVITY SURVEILLANCE", "53 WEEKS", 2, 9.4, 1.4),
     "log":   (20, y_log, 860, 150, "INTERCEPT LOG", "LATEST COMMITS", 4, 10.6, 1.3),
    }
    ready = lambda k: P[k][7] + P[k][8]
    s = []

    # shell prompt, master build bar, one bar per agent
    s.append(typed(20, 28, f"root@watchtower:~# ./swarm --build README.md --subject {D['login']}", .2, 13, INK, 55))
    s.append(f'<g class="blink">{mono(826, 28, "[REC]", RED, extra='font-weight="700"')}</g>')
    s.append(mono(20, 44, "=" * 110, DIM))
    s.append(mono(20, 66, "BUILD    ", INK, .5) + codebar(98, 66, 84, 100, .6, 11.8, RED, 1))
    jobs = ["frames + assets", "dossier + sweep", "telemetry + activity", "language signals", "commit intercepts"]
    for i, (name, color) in enumerate(AGENTS):
        mine = [p for p in P.values() if p[6] == i]
        a, b = min(p[7] for p in mine), max(p[7] + p[8] for p in mine)
        y = 90 + i * 18
        s.append(mono(20, y, f"{name:<9}", color, 1.0 + i * .12))
        s.append(codebar(98, y, 48, 100, a, b - a, color, 10 + i))
        s.append(mono(556, y, f"// {jobs[i]}", MUTED, 1.2 + i * .12))
        s.append(mono(810, y, "[ DONE ]", INK, b + .1))

    s += [frame(*P[k][:6], *P[k][7:], AGENTS[P[k][6]][1]) for k in P]

    # camera feed: the real avatar, pushed into red
    t = ready("cam")
    s.append(f'<g class="{show(t)}"><image href="{D["avatar"]}" x="50" y="208" width="269" height="240" '
             f'preserveAspectRatio="xMidYMid slice" filter="url(#redcam)"/>'
             f'<rect x="50" y="208" width="269" height="240" fill="url(#camscan)"/></g>')
    s.append(f'<g class="{show(t + 1.6)}"><rect class="sweep" x="50" y="208" width="269" height="2" fill="{HOT}"/>'
             f'<g class="blink"><path d="M126 282V262H146M222 262H242V282M242 370V390H222M146 390H126V370" fill="none" stroke="{INK}" stroke-width="2"/></g></g>')
    s.append(mono(50, 466, ">> FACE LOCK: SUBJECT IDENTIFIED", RED, t + 1.7))

    # dossier
    t = ready("dos")
    s.append(typed(382, 230, D["name"].upper(), t + .2, 28, INK, 22, 'font-weight="800"'))
    s.append(typed(382, 252, "@" + D["login"], t + .8, 14, RED, 40))
    lines = [""]
    for w in f'"{D["bio"] or "no transmission on record"}"'.split():
        if len(lines[-1]) + len(w) > 56:
            lines.append("")
        lines[-1] = (lines[-1] + " " + w).strip()
    for i, line in enumerate(lines[:3]):
        s.append(typed(382, 280 + i * 18, line, t + 1 + i * .6, 13, MUTED, 80))
    rows = [("STATUS", "BUILDING | LEARNING | SHIPPING"), ("LAST_TARGET", repos[0]["name"] if repos else "-"),
            ("LANGUAGES", ", ".join(l for l, _ in D["languages"][:4])), ("ASSETS", f"{D['repo_count']} repos / {D['stars']} stars"),
            ("FOLLOWERS", f"{D['followers']}")]
    for i, (k, v) in enumerate(rows):
        y, at = 348 + i * 25, t + 1.6 + i * .3
        s.append(mono(382, y, f"{k:.<13}", MUTED, at))
        s.append(typed(488, y, cut(v, 46), at + .1))

    # telemetry
    t = ready("tel")
    stats = [("CONTRIBUTIONS", D["contributions"]), ("COMMITS", D["commits"]), ("PULL_REQUESTS", D["prs"]),
             ("STREAK_NOW", f"{D['streak']}d"), ("STREAK_BEST", f"{D['best']}d")]
    for i, (k, v) in enumerate(stats):
        x = 40 + i * 168
        s.append(text(x, 554, v, 30, INK, t + .2 + i * .2, 'font-weight="800"'))
        s.append(mono(x, 576, "> " + k, RED, t + .3 + i * .2, size=11))

    # every repository
    t = ready("repo")
    gap = min(.25, 2.4 / max(1, len(listed)))
    for i, r in enumerate(listed):
        y, at = 642 + i * 21, t + .1 + i * gap
        s.append(mono(36, y, f"{i+1:02d}", RED, at))
        s.append(typed(64, y, cut(r["name"], 30), at, 13, INK, 80, 'font-weight="700"'))
        if r.get("new"):
            s.append(f'<g class="{show(at)}"><g class="blink"><rect x="318" y="{y-12}" width="40" height="15" fill="{RED}"/>'
                     f'{mono(322, y, "NEW!", "#000", size=13)}</g></g>')
        s.append(mono(370, y, cut(clean_len(r["desc"]) or "-- no description --", 45), MUTED, at + .2, size=12))
        s.append(mono(718, y, cut(r["lang"] or "-", 12), HOT, at + .3, size=12))
        s.append(text(866, y, f"*{r['stars']}", 12, INK, at + .3, 'text-anchor="end"'))
    if unlisted:
        note = f"+{unlisted} more " + ("awaiting first live sync" if D["seed"] else "not shown")
        s.append(mono(64, 642 + len(listed) * 21, note, RED, t + 2.6))

    # languages as code-filled bars
    t = ready("lang")
    for i, (lang, p) in enumerate(D["languages"][:5]):
        y = y_lang + 46 + i * 32
        s.append(mono(36, y, cut(lang, 12), INK, t + i * .2))
        s.append(codebar(140, y, 48, p, t + .1 + i * .35, 2.2, RED if i == 0 else HOT, 20 + i))

    # ASCII radar: 33 x 13 characters
    t, cx, cy = ready("radar"), 737, y_lang + 112
    def at_angle(radius, ang):
        return cx + math.cos(ang) * radius * 1.4, cy + math.sin(ang) * radius
    def glyph(x, y, c, color):
        return f'<text x="{x:.0f}" y="{y+4:.0f}" font-size="12" text-anchor="middle" fill="{color}">{escape(c)}</text>'
    g = "".join(glyph(*at_angle(r, a * math.tau / n), ".", MUTED if r > 60 else DIM)
                for r, n in ((26, 20), (52, 40), (78, 60)) for a in range(n))
    g += glyph(cx, cy, "+", INK)
    for f in range(16):
        ang = f * math.tau / 16
        ch = "-\\|/"[round(ang / (math.pi / 4)) % 4]
        beam = "".join(glyph(*at_angle(r, ang), ch, RED) for r in range(10, 78, 10))
        g += f'<g class="beam" opacity="0" style="animation-delay:{f*.25:.2f}s">{beam}</g>'
    for i in range(min(8, len(listed))):
        rnd = random.Random(listed[i]["name"])
        bx, by = at_angle(rnd.uniform(20, 68), rnd.uniform(0, math.tau))
        g += f'<g class="blink" style="animation-delay:{i*.2:.1f}s">{glyph(bx, by, str(i + 1), INK)}</g>'
    s.append(f'<g class="{show(t)}">{g}</g>')

    # activity as ASCII density
    t = ready("heat")
    for c, week in enumerate(D["weeks"][-53:]):
        cells = "".join(f'<text x="{52+c*15}" y="{y_heat+36+r*16}" font-size="14" font-weight="700" fill="{HEAT[v]}">{".:+#@"[v]}</text>'
                        for r, v in enumerate(week))
        s.append(f'<g class="{show(t + c*.035)}">{cells}</g>')
    s.append(f'<g class="{show(t+2)}"><rect class="hscan" x="52" y="{y_heat+24}" width="2" height="112" fill="{INK}"/></g>')
    s.append(mono(36, y_heat + 152, f"{D['contributions']} contributions / {D['active_days']} active days   legend  . : + # @", MUTED, t + 2, size=11))

    # commit log
    t = ready("log")
    for i, (date, repo, msg) in enumerate(D["log"][:5]):
        line = f"[{date or 'seed'}] {cut(repo, 30)} :: {msg}"
        s.append(typed(36, y_log + 36 + i * 20, cut(line, 100), t + .2 + i * .45, 13, INK if i == 0 else MUTED, 80))
    cy2 = y_log + 36 + len(D["log"][:5]) * 20
    s.append(f'<g class="{show(t+3)}"><g class="blink">{mono(36, cy2, "root@watchtower:~# _", RED)}</g></g>')

    stamp = "SEED SNAPSHOT :: AWAITING FIRST LIVE SYNC" if D["seed"] else f"DATA LAST CHANGED {D['synced']}"
    s.append(mono(20, H - 16, stamp, MUTED, 12.4, size=11))
    s.append(text(880, H - 16, "YOU ARE WATCHING THE SUBJECT BUILD ITSELF", 11, RED, 12.8, 'text-anchor="end"'))
    s += [cursor(i, P, H) for i in range(len(AGENTS))]

    static = """
.blink{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}
.j{animation:junk .21s steps(1) infinite;opacity:0}.j1{animation-delay:-.07s}.j2{animation-delay:-.14s}
@keyframes junk{0%{opacity:1}33.4%,100%{opacity:0}}
.sweep{animation:sweep 3s steps(30) infinite}@keyframes sweep{to{transform:translateY(240px)}}
.hscan{animation:hscan 7s steps(53) infinite}@keyframes hscan{to{transform:translateX(795px)}}
.beam{animation:beam 4s steps(1) infinite}@keyframes beam{0%{opacity:1}6.25%,100%{opacity:0}}
"""
    reduce = "@media (prefers-reduced-motion:reduce){*{animation:none!important}.cur{display:none}}"
    alt = f"{D['name']} surveillance terminal: {D['contributions']} contributions, {D['commits']} commits, {D['repo_count']} repositories"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
        f'font-family="Consolas,Menlo,\'DejaVu Sans Mono\',\'Courier New\',monospace">'
        f'<title>{clean(alt)}</title><style>{static}{"".join(CSS)}{reduce}</style><defs>'
        f'<pattern id="scan" width="3" height="3" patternUnits="userSpaceOnUse"><rect width="3" height="1" fill="#000"/></pattern>'
        f'<pattern id="camscan" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="1.4" fill="#000" opacity=".35"/></pattern>'
        f'<filter id="redcam" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="'
        f'.36 .72 .12 0 0  .05 .10 .02 0 0  .07 .14 .03 0 0  0 0 0 1 0"/></filter>'
        f'{"".join(CLIPS)}</defs><rect width="{W}" height="{H}" fill="{BG}"/>'
        + "".join(s) + f'<rect width="{W}" height="{H}" fill="url(#scan)" opacity=".3"/></svg>')

def clean_len(s):
    """Drop emoji and other wide glyphs that would break the character grid."""
    return re.sub(r"[^\x20-\x7e‘-…]", "", s).strip()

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
