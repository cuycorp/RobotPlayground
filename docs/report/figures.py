"""Figures for the RobotPlayground project definition report."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os

OUT = os.path.join(os.path.dirname(__file__), "build", "fig")
os.makedirs(OUT, exist_ok=True)

# Palette (dataviz reference palette, light mode)
TXT, TXT2, GRID = "#191919", "#666666", "#e3e3e3"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
GOOD, WARN, SERIOUS, CRIT = "#0aac23", "#fbb315", "#f18a59", "#dc3c3d"
MUTED = "#b8b8b8"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "text.color": TXT,
    "axes.edgecolor": MUTED, "axes.labelcolor": TXT2, "xtick.color": TXT2,
    "ytick.color": TXT, "axes.spines.top": False, "axes.spines.right": False,
})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# --------------------------------------------------------------------------
# F1: measured CPU latency vs. control budgets
def fig_latency():
    items = [
        ("Vision backbone, 1 camera\n(ResNet18, 640x480)", 348, "m"),
        ("Transformer encoder, ACT-sized\n(4 layers, d=512)", 383, "m"),
        ("Vision backbone, 2 cameras", 800, "m"),
        ("Full ACT inference, 2 cameras\n(sum of parts, estimate)", 1180, "e"),
        ("One training step, batch 8\n(backbone only)", 6422, "m"),
    ]
    fig, ax = plt.subplots(figsize=(7.4, 3.3))
    n = len(items)
    ys = list(range(n))[::-1]
    for y, (_, ms, kind) in zip(ys, items):
        col = GOOD if ms <= 33 else (WARN if ms <= 3333 else CRIT)
        ax.barh(y, ms, height=0.55, color=col, edgecolor="white", linewidth=1.5,
                hatch="////" if kind == "e" else None)
        lab = f"{ms:,} ms" + (" (est.)" if kind == "e" else "")
        if ms > 3333:
            lab += "  ->  100k steps take about 7.4 days. Train in the cloud."
        ax.text(ms * 1.1, y, lab, va="center", fontsize=8,
                color=CRIT if ms > 3333 else TXT, fontweight="bold" if ms > 3333 else "normal")
    ax.set_yticks(ys)
    ax.set_yticklabels([i[0] for i in items], fontsize=8)
    ax.set_xscale("log")
    ax.set_xlim(10, 300000)
    ax.set_ylim(-0.6, n + 0.55)
    ax.set_xlabel("milliseconds (log scale), measured on your i7-8565U, 8 threads, no GPU")
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.axvline(33, color=TXT2, linestyle="--", linewidth=1)
    ax.text(30, n - 0.05, "33 ms: one control step at 30 fps\n(the budget for per-step inference)",
            fontsize=7.2, color=TXT2, va="bottom", ha="right")
    ax.axvline(3333, color=TXT2, linestyle=":", linewidth=1.2)
    ax.text(3700, n - 0.05, "3.3 s: one ACT action chunk\n(100 actions at 30 fps)", fontsize=7.2,
            color=TXT2, va="bottom", ha="left")
    save(fig, "f1_latency.png")


# --------------------------------------------------------------------------
# F2: the connection chain and where it breaks
def fig_chain():
    steps = [
        ("Adapter", "2x WCH CH343\n1a86:55d3\nunique serials", "ok"),
        ("Driver", "cdc_acm bound\n-> /dev/ttyACM*", "ok"),
        ("Permissions", "in 'dialout' group\nbrltty inactive", "ok"),
        ("Port name", "ttyACM0/1 today;\nnumber changes\non every replug", "warn"),
        ("Saved port", "LeLab: follower =\n/dev/ttyACM4\n(does not exist)", "fail"),
        ("Robot type", "LeLab: so101_* only\nyour arms: SO-100", "warn"),
        ("Calibration", "LeLab: so101_follower/\nyours: so_follower/\nmagnus_*.json", "warn"),
        ("Version", "LeLab pins v0.7.0\nyour env: v0.5.2", "warn"),
    ]
    colors = {"ok": GOOD, "warn": WARN, "fail": CRIT}
    icons = {"ok": "✓", "warn": "!", "fail": "✗"}
    labels = {"ok": "works", "warn": "fragile / mismatch", "fail": "breaks"}
    fig, ax = plt.subplots(figsize=(7.6, 4.0))
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 2.55)
    ax.axis("off")
    w, h = 0.84, 0.8
    rows_y = [1.45, 0.42]
    for i, (title, body, st) in enumerate(steps):
        row, col = divmod(i, 4)
        x = col + 0.08
        y = rows_y[row]
        c = colors[st]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.05",
                                    facecolor=c + "22", edgecolor=c, linewidth=1.8 if st == "fail" else 1.3))
        ax.add_patch(plt.Circle((x + 0.09, y + h - 0.1), 0.06, color=c))
        ax.text(x + 0.09, y + h - 0.102, icons[st], ha="center", va="center", color="white",
                fontsize=8.5, fontweight="bold")
        ax.text(x + 0.18, y + h - 0.1, f"{i+1}. {title}", va="center", fontsize=8.2,
                fontweight="bold", color=TXT)
        ax.text(x + w / 2, y + 0.3, body, ha="center", va="center", fontsize=7.2, color=TXT,
                linespacing=1.3)
        if col < 3:
            ax.annotate("", xy=(x + w + 0.15, y + h / 2), xytext=(x + w + 0.01, y + h / 2),
                        arrowprops=dict(arrowstyle="-|>", color=TXT2, lw=1))
    ax.annotate("", xy=(0.5, rows_y[1] + h + 0.02), xytext=(3.5, rows_y[0] - 0.02),
                arrowprops=dict(arrowstyle="-|>", color=TXT2, lw=1))
    for j, st in enumerate(["ok", "warn", "fail"]):
        cx = 0.12 + j * 1.0
        ax.add_patch(plt.Circle((cx, 2.43), 0.045, color=colors[st]))
        ax.text(cx + 0.08, 2.43, labels[st], va="center", fontsize=7.8)
    ax.text(2.0, 0.17, "Steps 1-3 (the OS level) are healthy. It breaks at step 5, LeLab's saved port; "
            "steps 4, 6, 7 and 8 add risk.", ha="center", va="center", fontsize=7.8, color=CRIT,
            fontweight="bold")
    save(fig, "f2_chain.png")


# --------------------------------------------------------------------------
# F3: three-tier architecture
def fig_arch():
    fig, ax = plt.subplots(figsize=(7.6, 5.0))
    ax.set_xlim(0, 12)
    ax.set_ylim(-0.2, 8.4)
    ax.axis("off")
    CW = 3.2
    cols = {"lap": 0.05, "hf": 4.4, "neb": 8.75}

    def column(x0, ybot, title, col):
        ax.add_patch(FancyBboxPatch((x0, ybot), CW, 8.2 - ybot, boxstyle="round,pad=0,rounding_size=0.15",
                                    facecolor=col + "14", edgecolor=col, linewidth=1.4))
        ax.text(x0 + CW / 2, 7.82, title, ha="center", va="center", fontsize=8.2, fontweight="bold",
                linespacing=1.2)

    def box(x0, y, name, sub, col):
        ax.add_patch(FancyBboxPatch((x0 + 0.15, y), CW - 0.3, 0.9, boxstyle="round,pad=0,rounding_size=0.08",
                                    facecolor="white", edgecolor=col, linewidth=1))
        ax.text(x0 + 0.28, y + 0.6, name, fontsize=8, fontweight="bold", va="center")
        ax.text(x0 + 0.28, y + 0.27, sub, fontsize=6.7, color=TXT2, va="center")
        return (x0 + 0.15, y + 0.45), (x0 + CW - 0.15, y + 0.45)

    column(cols["lap"], 0.0, "YOUR LAPTOP\nedge, real time", BLUE)
    column(cols["hf"], 2.0, "HUGGING FACE HUB\nstorage + sharing", ORANGE)
    column(cols["neb"], 0.0, "NEBIUS AI CLOUD\nGPU, on demand", VIOLET)

    yrows = [6.25, 5.05, 3.85, 2.65, 0.35]
    box(cols["lap"], yrows[0], "Device registry", "profiles.yaml, by USB serial", BLUE)
    box(cols["lap"], yrows[1], "rp doctor + GUI", "checks + fix hints", BLUE)
    _, rec_r = box(cols["lap"], yrows[2], "Teleop + record", "lerobot, USB in-process", BLUE)
    box(cols["lap"], yrows[3], "Sim twin", "MuJoCo + URDF Studio", BLUE)
    _, cli_r = box(cols["lap"], yrows[4], "Robot client", "sends obs, runs actions", BLUE)

    ds_l, ds_r = box(cols["hf"], yrows[0], "Dataset repos", "LeRobotDataset v3", ORANGE)
    _, md_r = box(cols["hf"], yrows[1], "Model repos", "checkpoints + cards", ORANGE)
    box(cols["hf"], yrows[2], "Space: visualizer", "browse episodes, free", ORANGE)
    box(cols["hf"], yrows[3], "Space: project page", "demos + docs, free", ORANGE)

    tr_l, _ = box(cols["neb"], yrows[0], "Training VM", "lerobot-gpu, L40S / H100", VIOLET)
    box(cols["neb"], yrows[2], "Sim at scale (later)", "MJX / Isaac Lab", VIOLET)
    ps_l, _ = box(cols["neb"], yrows[4], "Policy server", "async_inference, gRPC", VIOLET)

    def arrow(p, q, col, style="-|>", rad=0.0):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=11, color=col, lw=1.7,
                                     connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2))

    def tag(x, y, text, col):
        ax.text(x, y, text, fontsize=6.6, ha="center", va="center", linespacing=1.15,
                bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor=col, lw=0.8))

    arrow(rec_r, ds_l, BLUE)
    tag(3.82, 5.6, "1 push\ndataset", BLUE)
    arrow((ds_r[0], ds_r[1] + 0.15), (tr_l[0], tr_l[1] + 0.15), BLUE)
    tag(8.17, 7.05, "2 pull\ndataset", BLUE)
    arrow((tr_l[0], tr_l[1] - 0.2), md_r, ORANGE)
    tag(8.17, 5.45, "3 push\ncheckpoint", ORANGE)
    arrow(cli_r, ps_l, VIOLET, style="<|-|>")
    tag(6.0, 1.3, "4 live loop: observations up, actions down\ngRPC over an SSH tunnel, ~30-60 ms round trip", VIOLET)
    ax.text(6.0, 0.12, "Zenoh (optional, Phase 6) could replace link 4\nonce several machines or robots need discovery",
            ha="center", va="center", fontsize=6.5, color=TXT2, style="italic")
    save(fig, "f3_arch.png")


# --------------------------------------------------------------------------
# F4: weighted decision scores, small multiples
def fig_scores(decisions):
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 4.8))
    for ax, (title, rows) in zip(axes.flat, decisions):
        rows = sorted(rows, key=lambda r: r[1])
        best = max(r[1] for r in rows)
        ys = range(len(rows))
        for y, (_, s) in zip(ys, rows):
            ax.barh(y, s, height=0.6, color=BLUE if s == best else MUTED,
                    edgecolor="white", linewidth=1.5)
            ax.text(s + 1.5, y, f"{s:.0f}", va="center", fontsize=8,
                    fontweight="bold" if s == best else "normal")
        ax.set_yticks(list(ys))
        ax.set_yticklabels([r[0] for r in rows], fontsize=7.4)
        ax.set_xlim(0, 108)
        ax.set_xticks([0, 50, 100])
        ax.tick_params(axis="x", labelsize=7)
        ax.set_title(title, fontsize=8.6, fontweight="bold", loc="left", color=TXT)
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
    fig.tight_layout()
    save(fig, "f4_scores.png")


# --------------------------------------------------------------------------
# F5: training time and cost to train ACT (100k steps)
def fig_training():
    rows = [
        ("Your laptop (CPU)", 178, 400, "7+ days (178 h is a measured lower bound)\n$0, laptop at 100% load", CRIT),
        ("Nebius L40S, preemptible", 4, 7, "about $3-5; may be interrupted,\nso resume from checkpoints", WARN),
        ("Nebius L40S, on demand", 4, 6, "about $6-9", GOOD),
        ("Nebius H100, on demand", 2, 3, "about $9-14", GOOD),
    ]
    fig, ax = plt.subplots(figsize=(7.4, 2.5))
    for y, (_, lo, hi, c, col) in enumerate(rows[::-1]):
        ax.barh(y, hi - lo, left=lo, height=0.5, color=col, edgecolor="white", linewidth=1.5)
        ax.text(hi * 1.2, y, c, va="center", fontsize=7.6)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows[::-1]], fontsize=8.2)
    ax.set_xscale("log")
    ax.set_xlim(1, 60000)
    ax.set_xlabel("wall-clock hours (log scale). Bars show estimated ranges.")
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    save(fig, "f5_training.png")


# --------------------------------------------------------------------------
# F6: roadmap
def fig_roadmap():
    phases = [
        ("P0  Fix connection (by-id, udev)", 0, 0.5, BLUE, "arms reconnect after any replug"),
        ("P1  Device registry + rp doctor", 0.5, 2, BLUE, "cold start to teleop in one command"),
        ("P2  Record + push to HF Hub", 2.5, 1.5, ORANGE, "50 episodes on the Hub"),
        ("P3  Train on Nebius", 4, 1.5, VIOLET, "first ACT checkpoint"),
        ("P4  Remote inference (async)", 5.5, 1.5, VIOLET, "policy drives the real arm"),
        ("GUI  Web dashboard over the core", 4.5, 3.5, MAGENTA, "Devices, Session, Train screens"),
        ("P5  Sim twin (MuJoCo, URDF Studio)", 3, 5, AQUA, "sim mirrors the real arm"),
        ("P6  Optional: Zenoh, multi-device", 8, 2, MUTED, "only if needed"),
    ]
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    for y, (_, s, d, col, m) in enumerate(phases[::-1]):
        ax.barh(y, d, left=s, height=0.55, color=col, edgecolor="white", linewidth=1.5)
        ax.plot(s + d, y, marker="D", color=TXT, markersize=5)
        ax.text(s + d + 0.18, y, m, va="center", fontsize=7, color=TXT2)
    ax.set_yticks(range(len(phases)))
    ax.set_yticklabels([p[0] for p in phases[::-1]], fontsize=8)
    ax.set_xlim(0, 14)
    ax.set_ylim(-0.6, 8.0)
    ax.set_xticks(range(0, 11))
    ax.set_xlabel("weeks (part-time, learning pace)")
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.axvline(7, color=RED, lw=1, ls="--")
    ax.text(7.08, 7.6, "first learned policy on real hardware", color=RED, fontsize=7.4,
            fontweight="bold", va="center")
    for j, (c, t) in enumerate([(BLUE, "foundation"), (ORANGE, "Hugging Face"), (VIOLET, "Nebius"),
                                (MAGENTA, "GUI"), (AQUA, "simulation"), (MUTED, "optional")]):
        yy = 6.6 - j * 0.5
        ax.add_patch(plt.Rectangle((11.3, yy - 0.15), 0.35, 0.3, color=c))
        ax.text(11.8, yy, t, fontsize=7.2, va="center")
    save(fig, "f6_roadmap.png")
