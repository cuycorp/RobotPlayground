"""Diagram of what exists on the laptop at the end of slice 0. Numbers are the order of the make commands."""
INK, INK2, BLUE, RULE = "#191919", "#5c6670", "#257de0", "#b9c1c8"


def _t(x, y, s, size=10.5, w=400, c=INK, anchor="start", mono=False):
    f = ' font-family="DejaVu Sans Mono, monospace"' if mono else ""
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" fill="{c}" text-anchor="{anchor}"{f}>{s}</text>'


def _box(x, y, w, h, fill="#fff", line=RULE, sw=1.2, dash=False, r=7):
    d = ' stroke-dasharray="4 3"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{line}" stroke-width="{sw}"{d}/>'


def _num(x, y, n):
    return f'<circle cx="{x}" cy="{y}" r="9" fill="{BLUE}"/>' + _t(x, y + 3.8, n, 10.5, 700, "#fff", "middle")


def _arrow(x, y1, y2):
    s = 1 if y2 > y1 else -1
    return (f'<path d="M{x} {y1}V{y2 - 2 * s}M{x - 4} {y2 - 6 * s}L{x} {y2 - s}L{x + 4} {y2 - 6 * s}" fill="none" stroke="{BLUE}" stroke-width="1.6"/>')


def _file(x, w, name, l1, l2, n=None):
    return (_box(x, 338, w, 66) + _t(x + 10, 357, name, 9.6, 700, mono=True) + _t(x + 10, 375, l1, 9.6, c=INK2) + _t(x + 10, 390, l2, 9.6, c=INK2)
            + (_num(x + w - 4, 338, n) if n else ""))


def slice0():
    o = '<path d="M8 1H452a7 7 0 0 1 7 7V92a7 7 0 0 0 7 7H712a7 7 0 0 1 7 7V412a7 7 0 0 1 -7 7H8a7 7 0 0 1 -7 -7V8a7 7 0 0 1 7 -7Z" fill="#f5f7f9" stroke="#b9c1c8" stroke-width="1.2"/>'
    o += _t(14, 20, "YOUR LAPTOP", 9.5, 700, INK2)
    # result in the terminal
    o += _box(14, 30, 431, 58, "#20262c", "#20262c") + _t(26, 49, "Your terminal", 10.5, 700, "#fff")
    o += _t(26, 65, "What is ready, what is missing,", 9.8, c="#d5dbe0") + _t(26, 79, "what the task will cost", 9.8, c="#d5dbe0")
    o += _t(433, 63, "make status", 10, 700, "#9dc8f7", "end", True) + _num(445, 30, 5) + _arrow(230, 122, 90)
    o += _t(240, 110, "shows the result", 9.6, c=INK2)
    # internet
    o += _box(486, 14, 214, 58, "#fff", RULE, 1.2) + _t(498, 34, "Internet", 10.5, 700) + _t(498, 50, "Price list of rented computers", 9.8, c=INK2) + _t(498, 63, "(GPUs), now from Nebius", 9.8, c=INK2)
    o += _arrow(593, 74, 122)
    # containers
    o += _box(14, 124, 431, 164, "#e9f2fd", BLUE, 1.8) + _t(28, 146, "app", 13, 700, mono=True) + _t(60, 146, "Docker container for the robot", 10.5, c=INK2)
    o += _box(28, 158, 196, 54) + _t(38, 177, "LeRobot 0.7.0", 10.5, 700) + _t(38, 194, "The robot software, ready to use", 9.6, c=INK2)
    o += _box(235, 158, 196, 54) + _t(245, 177, "The rp command", 10.5, 700) + _t(245, 194, "rp status, rp balance", 9.4, c=INK2, mono=True)
    o += _box(28, 222, 196, 54, "none", RULE, 1.2, True) + _t(38, 241, "Arms and camera", 10.5, 600, INK2) + _t(38, 258, "Not used yet: from slice 1", 9.6, c=INK2)
    o += _box(235, 222, 196, 54, "none", RULE, 1.2, True) + _t(245, 241, "Web app", 10.5, 600, INK2) + _t(245, 258, "Not built yet: slice 4", 9.6, c=INK2)
    o += _box(486, 124, 214, 164, "#e9f2fd", BLUE, 1.8) + _t(500, 146, "gpu", 13, 700, mono=True) + _t(532, 146, "Docker container for renting", 10.5, c=INK2)
    o += _box(500, 158, 186, 54) + _t(510, 177, "SkyPilot", 10.5, 700) + _t(510, 194, "Looks up the GPU price", 9.6, c=INK2)
    o += _box(500, 222, 186, 54, "none", RULE, 1.2, True) + _t(510, 241, "Rent a computer", 10.5, 600, INK2) + _t(510, 258, "Not used yet: slice 8", 9.6, c=INK2)
    o += _num(445, 124, 2) + _num(700, 124, 2)
    # files
    o += _t(14, 326, "FILES THAT STAY", 9.5, 700, INK2)
    o += _file(14, 116, ".env", "Your settings", "and keys", 1) + _file(142, 142, "so100-fc.yaml", "Your robot, cameras", "and task")
    o += _file(296, 128, "balance.json", "Your GPU credits,", "as you typed them", 4) + _file(436, 264, "gpu.json", "The GPU price and the date it was read.", "Both containers can open this file", 3)
    o += _arrow(142 + 71, 336, 290) + _arrow(330, 290, 336) + _arrow(372, 336, 290) + _arrow(593, 290, 336)
    o += '<path d="M120 336V292M116 296L120 291L124 296" fill="none" stroke="#257de0" stroke-width="1.6"/>'
    o += '<path d="M440.500 336V292M436.500 296L440.500 291L444.500 296" fill="none" stroke="#257de0" stroke-width="1.6"/>'
    return f'<svg viewBox="0 0 720 420" style="width:100%;display:block;margin:4pt 0" font-family="Inter, sans-serif">{o}</svg>'
