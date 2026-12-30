"""Shared building blocks for the v7 report: icons, status chips, scored tables, small drawings."""
import base64
import glob
import html
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_CACHE = os.path.join(HERE, "icons")
LUCIDE = os.path.expanduser("~/Desktop/Robotics/urdf-studio/node_modules/lucide-react/dist/esm/icons")


def _load_icon(name):
    """Inner SVG of a lucide icon. Cached in ./icons so the build does not depend on another repo."""
    cached = os.path.join(ICON_CACHE, name + ".svg")
    if os.path.exists(cached):
        return open(cached).read()
    src = open(os.path.join(LUCIDE, name + ".js")).read()
    parts = []
    for tag, attrs in re.findall(r'\[\s*"(\w+)",\s*\{([^}]*)\}\s*\]', src):
        pairs = re.findall(r'(\w+):\s*"([^"]*)"', attrs)
        parts.append("<%s %s/>" % (tag, " ".join('%s="%s"' % (k, v) for k, v in pairs if k != "key")))
    if not parts:
        raise ValueError("no shapes parsed for icon " + name)
    os.makedirs(ICON_CACHE, exist_ok=True)
    open(cached, "w").write("".join(parts))
    return "".join(parts)


def icon(name, size=16, color="currentColor", width: float = 2, cls=""):
    return (f'<svg class="ic {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">'
            f'{_load_icon(name)}</svg>')


# ------------------------------------------------------------------ status: one language everywhere
# green = running / ready, red = not running / not connected, yellow = needs a step from the user
STATUS_ICON = {"g": "circle-check", "r": "circle-x", "y": "hand", "n": "info"}


def chip(kind, text):
    return f'<span class="chip {kind}">{icon(STATUS_ICON[kind], 12, width=2.4)}{text}</span>'


def tag(text, kind=""):
    return f'<span class="tag {kind}">{text}</span>'


def code(text):
    return f"<code>{html.escape(text)}</code>"


def pre(text, title=None, ic="terminal"):
    head = f'<div class="pre-h">{icon(ic, 12)}{title}</div>' if title else ""
    body = re.sub(r"(^|\s)(#[^\n]*)", r'\1<i>\2</i>', html.escape(text.strip("\n"), quote=False))
    return f'<div class="pre">{head}<pre>{body}</pre></div>'


def table(head, rows, widths=None, cls=""):
    cols = "".join(f'<col style="width:{w}%">' for w in widths) if widths else ""
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(c if c.startswith("<td") else f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><colgroup>{cols}</colgroup><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def callout(title, body, kind="n", ic=None):
    return (f'<div class="callout {kind}"><div class="co-i">{icon(ic or STATUS_ICON[kind], 18)}</div>'
            f'<div><b>{title}</b><div>{body}</div></div></div>')


# ------------------------------------------------------------------ scored decisions
RAMP = {1: "#ffffff", 2: "#e6f0fc", 3: "#cce3fd", 4: "#9dc8f7", 5: "#6aabf1"}


def totals(criteria, options):
    wsum = sum(w for _, w, *_ in criteria)
    return [round(sum(c[1] * s for c, s in zip(criteria, o[1])) / (5 * wsum) * 100) for o in options]


def scored(criteria, options):
    tot = totals(criteria, options)
    best = max(tot)
    head = "".join(f'<th class="c">{c[0]}<small>weight {c[1]}</small></th>' for c in criteria)
    body = ""
    for (name, sc, com), t in zip(options, tot):
        cells = "".join(f'<td class="c" style="background:{RAMP[s]}">{s}</td>' for s in sc)
        win = " class='win'" if t == best else ""
        body += (f"<tr{win}><td><b>{name}</b></td>{cells}"
                 f'<td class="c score">{t}</td><td class="com">{com}</td></tr>')
    return (f'<table class="scored"><thead><tr><th style="width:19%">Option</th>{head}<th class="c">Score</th>'
            f'<th style="width:29%">Why</th></tr></thead><tbody>{body}</tbody></table>')


# ------------------------------------------------------------------ drawings
def arm(w=220, h=180, body="#f2f2f2", line="#4a4a4a", accent="#257de0", pose="a", ghost=False):
    """Side view of an SO-100 style arm: base, upper arm, forearm, wrist, gripper."""
    P = {"a": [(60, 150), (60, 118), (92, 58), (150, 72), (176, 96)],
         "b": [(60, 150), (60, 118), (78, 52), (138, 50), (170, 74)]}[pose]
    op = ' opacity=".28"' if ghost else ""
    seg = "".join(
        f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{line}" stroke-width="19" stroke-linecap="round"/>'
        f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{body}" stroke-width="15" stroke-linecap="round"/>'
        for a, b in zip(P[1:], P[2:]))
    j = "".join(f'<circle cx="{x}" cy="{y}" r="7.5" fill="{accent}" stroke="#fff" stroke-width="2"/>' for x, y in P[1:])
    gx, gy = P[-1]
    grip = (f'<path d="M{gx+4} {gy+4} q16 2 18 20 M{gx-2} {gy+8} q2 14 14 20" fill="none" stroke="{line}" '
            f'stroke-width="5" stroke-linecap="round"/>')
    base = (f'<rect x="32" y="126" width="56" height="30" rx="5" fill="{body}" stroke="{line}" stroke-width="2"/>'
            f'<rect x="22" y="154" width="76" height="8" rx="3" fill="{line}"/>')
    return f'<svg width="{w}" height="{h}" viewBox="0 0 220 180"><g{op}>{base}{seg}{grip}{j}</g></svg>'


def camera_view(w, h, kind="front"):
    """Illustrated camera frame: table, cube, gripper. Not a photo."""
    if kind == "front":
        scene = ('<rect width="320" height="240" fill="#dfe5ea"/><rect y="128" width="320" height="112" fill="#c9b79c"/>'
                 '<rect x="208" y="164" width="30" height="26" rx="2" fill="#f47230"/>'
                 '<rect x="254" y="178" width="52" height="22" rx="3" fill="none" stroke="#257de0" stroke-width="3" stroke-dasharray="6 4"/>'
                 '<g transform="translate(64,12) scale(1.05)">' + re.sub(r"^<svg[^>]*>|</svg>$", "", arm()) + "</g>")
    else:
        scene = ('<rect width="320" height="240" fill="#c9b79c"/><rect x="122" y="92" width="76" height="66" rx="4" fill="#f47230"/>'
                 '<path d="M60 240 L104 120 L122 126 L100 240Z M260 240 L216 120 L198 126 L220 240Z" fill="#4a4a4a"/>')
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 320 240" preserveAspectRatio="xMidYMid slice" '
            f'style="border-radius:6px;display:block">{scene}</svg>')


def arm_apart(style="width:100%"):
    """The SO-100 with its parts pulled apart. Picture made with Three.js from the shapes in MuJoCo Menagerie (Apache 2.0)."""
    img = base64.b64encode(open(os.path.join(HERE, "img", "arm_apart.png"), "rb").read()).decode()
    num = "".join(f'<circle cx="{x}" cy="{y}" r="13" fill="#191919" stroke="#fff" stroke-width="2"/><text x="{x}" y="{y + 5}" text-anchor="middle" font-size="14" font-weight="700" fill="#fff">{n}</text>'
                  for n, x, y in [(1, 630, 526), (2, 593, 382), (3, 579, 141), (4, 464, 102), (5, 351, 139), (6, 264, 178)])
    names = "".join(f'<text x="{x}" y="{y}" text-anchor="{a}" font-size="14" font-weight="600" fill="#3b444c">{t}</text>'
                    for t, x, y, a in [("Moving jaw", 20, 262, "start"), ("Fixed jaw", 128, 240, "start"), ("Wrist", 262, 60, "middle"), ("Forearm", 392, 20, "end"), ("Upper arm", 408, 245, "end"),
                                       ("Shoulder", 410, 385, "end"), ("Base", 410, 560, "end")])
    return (f'<svg viewBox="0 0 682 610" style="display:block;border-radius:8px;{style}" font-family="Inter, sans-serif"><image href="data:image/png;base64,{img}" width="682" height="610"/>{names}{num}</svg>')


def find_chrome():
    c = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
    return "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else sorted(c)[-1]
