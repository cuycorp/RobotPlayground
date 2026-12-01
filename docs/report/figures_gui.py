"""GPU-history chart and GUI wireframe mockups for the report."""
import os
import datetime as dt
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from figures import (save, TXT, TXT2, GRID, BLUE, ORANGE, AQUA, VIOLET, MAGENTA, RED,
                     GOOD, WARN, CRIT, MUTED)

HERE = os.path.dirname(__file__)
LINE, PANEL, BG = "#d6d6d6", "#f6f7f9", "#ffffff"
T_GOOD_HEX = "#e3f5e6"


# --------------------------------------------------------------------------
# F7: MX150 presence and PCIe errors per boot
def fig_gpu_history():
    rows = []
    for line in open(os.path.join(HERE, "data", "gpu_history.txt")):
        p = line.split()
        if len(p) < 6 or not p[1].startswith("2026"):
            continue
        kv = dict(x.split("=") for x in p[2:])
        rows.append((dt.date.fromisoformat(p[1]), int(kv["nv"]), int(kv["broken"]), int(kv["rxerr"])))
    fig, ax = plt.subplots(figsize=(7.6, 2.9))
    for i, (d, nv, br, rx) in enumerate(rows):
        if nv == 0:
            ax.plot(i, 0.45, marker="x", color=MUTED, markersize=5, mew=1.4)
        elif rx == 0:
            ax.plot(i, 0.45, marker="o", color=GOOD if br == 0 else WARN, markersize=4.5)
        else:
            ax.bar(i, rx, width=0.75, color=WARN if rx < 100 else CRIT, edgecolor="white", linewidth=0.5)
    ax.set_yscale("symlog", linthresh=1)
    ax.set_ylim(0, 12000)
    ax.set_ylabel("PCIe receive errors per boot", fontsize=8)
    ticks = [i for i, r in enumerate(rows) if i == 0 or r[0].month != rows[i - 1][0].month]
    ax.set_xticks(ticks)
    ax.set_xticklabels([rows[i][0].strftime("%b") for i in ticks], fontsize=8)
    ax.set_xlim(-1, len(rows))
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    # annotations
    sep = next(i for i, r in enumerate(rows) if r[0] == dt.date(2026, 9, 4))
    ax.annotate("4 Sep: your lspci note\n(MX150 visible)", xy=(sep, max(rows[sep][3], 0.45)), xytext=(sep - 14, 900),
                fontsize=7.2, color=TXT, arrowprops=dict(arrowstyle="->", color=TXT2, lw=0.8))
    last = max(i for i, r in enumerate(rows) if r[1] > 0)
    ax.axvline(last + 0.5, color=CRIT, lw=1.1, ls="--")
    ax.text(last + 1.2, 2500, "3 Nov: last boot with the GPU.\nSince then: 26 boots, absent\n(PCIe slot gone too)",
            fontsize=7.4, color=CRIT, fontweight="bold", va="center")
    peak = max(range(len(rows)), key=lambda i: rows[i][3])
    ax.annotate(f"{rows[peak][3]:,} errors in one boot", xy=(peak, rows[peak][3]), xytext=(peak + 4, 7000),
                fontsize=7.2, arrowprops=dict(arrowstyle="->", color=TXT2, lw=0.8))
    for j, (c, t, m) in enumerate([(GOOD, "present, 0 errors", "o"), (WARN, "present, under 100 errors", "s"),
                                   (CRIT, "present, 100+ errors", "s"), (MUTED, "absent", "x")]):
        ax.plot([], [], marker=m, ls="", color=c, label=t, markersize=6)
    ax.legend(loc="upper left", fontsize=7, frameon=False, ncol=4, bbox_to_anchor=(0, 1.16))
    save(fig, "f7_gpu_history.png")


# --------------------------------------------------------------------------
# wireframe helpers
def rbox(ax, x, y, w, h, fc=BG, ec=LINE, lw=0.9, r=0.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                facecolor=fc, edgecolor=ec, linewidth=lw))


def chip(ax, x, y, text, col, fs=6.2, w=None):
    w = w or (len(text) * 0.95 + 2.2)
    rbox(ax, x, y, w, 2.6, fc=col + "22", ec=col, lw=0.8, r=1.2)
    ax.text(x + w / 2, y + 1.3, text, ha="center", va="center", fontsize=fs, color=TXT)
    return w


def callout(ax, n, x, y, tx, ty):
    ax.annotate("", xy=(x, y), xytext=(tx, ty), arrowprops=dict(arrowstyle="-", color=MAGENTA, lw=0.9))
    ax.add_patch(plt.Circle((tx, ty), 1.5 if n < 10 else 1.9, color=MAGENTA, zorder=5))
    ax.text(tx, ty, str(n), ha="center", va="center", color="white", fontsize=7, fontweight="bold", zorder=6)


def window(ax, title, active, nav=("Devices", "Session", "Data", "Train", "Sim", "Doctor log")):
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    ax.axis("off")
    rbox(ax, 0.5, 0.5, 99, 69, fc=BG, ec="#9a9a9a", lw=1.2, r=1.5)
    ax.add_patch(Rectangle((0.5, 65.5), 99, 4, facecolor="#ececec", edgecolor="none"))
    for k, c in enumerate(["#ec6a5e", "#f4bf4f", "#61c554"]):
        ax.add_patch(plt.Circle((3 + k * 2.4, 67.5), 0.8, color=c))
    ax.text(50, 67.5, title, ha="center", va="center", fontsize=6.8, color=TXT2)
    ax.add_patch(Rectangle((0.5, 0.5), 14, 65, facecolor=PANEL, edgecolor="none"))
    ax.text(7.5, 61.6, "RP", fontsize=9, fontweight="bold", ha="center", va="center", color=BLUE)
    for k, n in enumerate(nav):
        y = 56 - k * 5
        if n == active:
            rbox(ax, 1.5, y - 1.6, 12, 3.4, fc=BLUE + "22", ec=BLUE, lw=0.8, r=0.8)
        ax.text(3, y, n, fontsize=6.6, va="center", color=TXT, fontweight="bold" if n == active else "normal")


def topbar(ax, nebius_text, nebius_col):
    ax.text(17, 61.6, "Profile: magnus-desk ▾", fontsize=6.8, va="center", fontweight="bold")
    x = 46
    x += chip(ax, x, 60.3, "LeRobot 0.5.2", BLUE) + 1
    x += chip(ax, x, 60.3, "✓ HF: cuycorp", GOOD) + 1
    chip(ax, x, 60.3, nebius_text, nebius_col)
    ax.plot([15, 99], [58.3, 58.3], color=LINE, lw=0.8)


def device_card(ax, x, y, w, h, title, status, col, lines, action=None):
    rbox(ax, x, y, w, h, ec=col, lw=1.2)
    ax.add_patch(plt.Circle((x + 2.4, y + h - 2.4), 1.1, color=col))
    ax.text(x + 4.5, y + h - 2.4, title, fontsize=7, fontweight="bold", va="center")
    ax.text(x + w - 1.5, y + h - 2.4, status, fontsize=6, va="center", ha="right", color=col, fontweight="bold")
    for k, (txt, c) in enumerate(lines):
        ax.text(x + 2, y + h - 6 - k * 2.6, txt, fontsize=5.7, va="center", color=c or TXT)
    if action:
        rbox(ax, x + w - 12.5, y + 1.2, 11, 2.8, fc=col, ec=col, r=0.8)
        ax.text(x + w - 7, y + 2.6, action, fontsize=6, ha="center", va="center", color="white", fontweight="bold")


# --------------------------------------------------------------------------
# F8: Devices screen
def fig_gui_devices():
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    window(ax, "localhost:8000 / devices", "Devices")
    topbar(ax, "Nebius: no VM running", GOOD)
    ok, warn, off = GOOD, WARN, MUTED
    device_card(ax, 16, 38, 40, 18.5, "Follower arm", "READY", ok, [
        ("✓ USB 1a86:55d3  serial 5B14033769", None),
        ("✓ /dev/serial/by-id/usb-1a86_...5B14033769-if00", None),
        ("✓ motors 6/6 respond   ✓ supply 12.1 V", None),
        ("✓ calibration magnus_follower.json", None)])
    device_card(ax, 58, 38, 40, 18.5, "Leader arm", "PORT BUSY", warn, [
        ("✓ USB 1a86:55d3  serial 5876042951", None),
        ("✓ driver cdc_acm -> ttyACM1", None),
        ("✗ port held by PID 4121 (phosphobot)", CRIT),
        ("fix: stop that process, then re-check", TXT2)], action="Release port")
    device_card(ax, 16, 19, 40, 17, "Front camera", "READY", ok, [
        ("✓ 0c45:671b  640x480 MJPG 30 fps", None),
        ("✓ measured 29.8 fps over 3 s", None)])
    rbox(ax, 41, 21, 13, 9, fc="#e9eef5", ec=LINE)
    ax.text(47.5, 25.5, "live\npreview", fontsize=5.5, ha="center", va="center", color=TXT2)
    device_card(ax, 58, 19, 40, 17, "Wrist camera", "NOT CONNECTED", off, [
        ("expected on USB 3 port (left side)", TXT2),
        ("no device with path pci-...usb-0:2:1.0", TXT2)])
    # unassigned tray
    rbox(ax, 16, 13.2, 82, 4.6, fc=PANEL, ec=LINE)
    ax.text(18, 15.5, "Unassigned:  USB serial adapter 1a86:55d3 (serial 7A21...)", fontsize=6.2, va="center")
    rbox(ax, 74, 14, 22.5, 3, fc=BLUE, ec=BLUE, r=0.8)
    ax.text(85.2, 15.5, "Assign as... ▾", fontsize=6.2, ha="center", va="center", color="white", fontweight="bold")
    # doctor log
    rbox(ax, 16, 1.5, 82, 10.5, fc="#1e1f24", ec="#1e1f24")
    logs = [("$ rp doctor --profile magnus-desk", "#cfcfcf"),
            ("✓ usb      1a86:55d3 x2   (lsusb)", "#7bd88f"),
            ("✓ port     by-id links resolved   (/dev/serial/by-id)", "#7bd88f"),
            ("✗ busy     /dev/ttyACM1 -> PID 4121 phosphobot   (fuser)", "#ff8a8a")]
    for k, (t, c) in enumerate(logs):
        ax.text(17.5, 10.2 - k * 2.3, t, fontsize=5.7, family="DejaVu Sans Mono", color=c, va="center")
    callout(ax, 1, 50, 62.9, 41, 63.9)
    callout(ax, 2, 84, 62.9, 74, 63.9)
    callout(ax, 3, 89, 45.3, 95.5, 45.3)
    callout(ax, 4, 91, 39.2, 91, 36.9)
    callout(ax, 5, 63.5, 15.5, 68.5, 15.5)
    callout(ax, 6, 82, 4.4, 95, 6)
    save(fig, "f8_gui_devices.png")


# --------------------------------------------------------------------------
# F9: Session (record) and Train screens side by side
def fig_gui_session_train():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.8, 3.5))
    # ---- session
    window(a1, "localhost:8000 / session", "Session")
    a1.text(17, 61.6, "Record: so100_pick_cube_20261201", fontsize=6.2, va="center", fontweight="bold")
    for k, n in enumerate(["front", "wrist"]):
        rbox(a1, 16 + k * 21, 38, 20, 17, fc="#e9eef5", ec=LINE)
        a1.text(26 + k * 21, 46.5, f"{n} camera\n(Rerun stream)", fontsize=5.6, ha="center", va="center", color=TXT2)
    a1.text(59, 55.5, "joints  leader / follower", fontsize=5.6, color=TXT2)
    joints = [("pan", .55, .54), ("lift", .30, .31), ("elbow", .72, .70), ("w.flex", .40, .47), ("w.roll", .62, .62), ("grip", .15, .15)]
    for k, (n, l, f) in enumerate(joints):
        y = 52 - k * 2.6
        a1.text(59, y, n, fontsize=5.2, va="center")
        a1.add_patch(Rectangle((68, y - 0.5), 30 * l, 0.9, color=BLUE))
        a1.add_patch(Rectangle((68, y - 1.3), 30 * f, 0.7, color=CRIT if abs(l - f) > .05 else AQUA))
    rbox(a1, 16, 25, 82, 10, fc=PANEL, ec=LINE)
    a1.add_patch(plt.Circle((20.5, 30), 2.2, color=CRIT))
    a1.text(25, 31.2, "Episode 12 / 50     00:17 / 00:30", fontsize=6.6, fontweight="bold", va="center")
    a1.text(25, 28, "task: \"Pick the red cube and place it in the bowl\"", fontsize=5.6, va="center", color=TXT2)
    rbox(a1, 16, 3, 82, 19.5, fc="#1e1f24", ec="#1e1f24")
    cmd = ["# exact command this screen runs", "lerobot-record \\", "  --robot.type=so100_follower \\",
           "  --robot.port=/dev/serial/by-id/...5B14 \\", "  --dataset.repo_id=cuycorp/so100_pick..."]
    for k, t in enumerate(cmd):
        a1.text(17.5, 20 - k * 3.3, t, fontsize=5.4, family="DejaVu Sans Mono", color="#cfcfcf" if k else "#8f8f8f")
    callout(a1, 7, 75, 46, 95, 58)
    callout(a1, 8, 60, 12, 95, 20)
    # ---- train
    window(a2, "localhost:8000 / train", "Train")
    chip(a2, 17, 60.3, "● Nebius VM running  L40S  $0.74/h", WARN, w=40)
    rbox(a2, 16, 40, 82, 16, ec=VIOLET, lw=1.2)
    a2.text(18, 53, "act  <-  cuycorp/so100_pick_cube_20261201", fontsize=6.6, fontweight="bold", va="center")
    a2.text(18, 49.5, "step 42,000 / 100,000", fontsize=6, va="center")
    a2.add_patch(Rectangle((18, 46.5), 60, 1.6, color="#e6e6e6"))
    a2.add_patch(Rectangle((18, 46.5), 60 * 0.42, 1.6, color=VIOLET))
    a2.text(18, 43, "elapsed 2 h 10 min     cost so far $1.61     ETA 2 h 55 min", fontsize=5.8, va="center", color=TXT2)
    xs = np.linspace(0, 1, 40)
    ys = 0.25 + 0.7 * np.exp(-4 * xs) + 0.03 * np.sin(25 * xs)
    a2.plot(80 + 16 * xs, 42 + 11 * ys, color=VIOLET, lw=1)
    a2.text(88, 54, "loss", fontsize=5.4, ha="center", color=TXT2)
    rbox(a2, 16, 27, 82, 10.5, fc=T_GOOD_HEX, ec=GOOD)
    a2.text(18, 34, "✓ Auto-stop armed: VM stops when the job ends or fails", fontsize=6.2, va="center")
    a2.text(18, 30.5, "✓ Hard limit 6 h  ·  checkpoints every 5k steps -> Hub", fontsize=6.2, va="center")
    rbox(a2, 16, 19, 30, 5.5, fc=CRIT, ec=CRIT, r=1)
    a2.text(31, 21.75, "Stop VM now", fontsize=7, ha="center", va="center", color="white", fontweight="bold")
    a2.text(16, 15, "Checkpoints on the Hub", fontsize=6.2, fontweight="bold")
    for k, t in enumerate(["040000  pushed 12:58", "035000  pushed 12:40", "030000  pushed 12:21"]):
        a2.text(17, 11.5 - k * 3, "✓ " + t, fontsize=5.8, va="center")
    callout(a2, 9, 52, 61.6, 70, 64.3)
    callout(a2, 10, 90, 27.3, 94, 24.2)
    callout(a2, 11, 46, 21.7, 60, 21.7)
    fig.tight_layout(w_pad=1.2)
    save(fig, "f9_gui_session_train.png")


if __name__ == "__main__":
    fig_gpu_history(); fig_gui_devices(); fig_gui_session_train()
    print("ok")
