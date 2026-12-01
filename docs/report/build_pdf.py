"""Build docs/RobotPlayground_Project_Definition.pdf

    cd docs/report
    uv run --no-project --with reportlab --with matplotlib --with numpy python build_pdf.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures as F
import figures_gui as G

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Image,
                                Table, TableStyle, PageBreak, KeepTogether, Preformatted)

HERE = os.path.dirname(os.path.abspath(__file__))
OUTPDF = os.path.join(HERE, "..", "RobotPlayground_Project_Definition.pdf")
FIG = F.OUT
DATE = "1 Dec 2026"

D = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("Sans", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-B", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-I", D + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("Mono", D + "DejaVuSansMono.ttf"))
registerFontFamily("Sans", normal="Sans", bold="Sans-B", italic="Sans-I", boldItalic="Sans-B")

C = colors.HexColor
TXT, TXT2, RULE = C("#191919"), C("#666666"), C("#dddddd")
BLUE, ORANGE, VIOLET, AQUA, MAGENTA = C("#257de0"), C("#f47230"), C("#6a4ce2"), C("#00b894"), C("#ee7fac")
GOOD, WARN, SERIOUS, CRIT = C("#0aac23"), C("#fbb315"), C("#f18a59"), C("#dc3c3d")
T_GOOD, T_WARN, T_CRIT, T_BLUE, T_GRAY = (C("#e3f5e6"), C("#fff3d6"), C("#fbe2e2"),
                                         C("#e6f0fc"), C("#f4f4f4"))

ss = {}
ss["body"] = ParagraphStyle("body", fontName="Sans", fontSize=9.2, leading=13.4, textColor=TXT, spaceAfter=5)
ss["small"] = ParagraphStyle("small", parent=ss["body"], fontSize=7.8, leading=10.4)
ss["cell"] = ParagraphStyle("cell", parent=ss["body"], fontSize=7.6, leading=9.8, spaceAfter=0)
ss["cellb"] = ParagraphStyle("cellb", parent=ss["cell"], fontName="Sans-B")
ss["h1"] = ParagraphStyle("h1", fontName="Sans-B", fontSize=15, leading=19, textColor=TXT, spaceBefore=4, spaceAfter=8)
ss["h2"] = ParagraphStyle("h2", fontName="Sans-B", fontSize=11, leading=14, textColor=TXT, spaceBefore=8, spaceAfter=4)
ss["cap"] = ParagraphStyle("cap", fontName="Sans-I", fontSize=7.8, leading=10.5, textColor=TXT2, spaceBefore=2, spaceAfter=9)
ss["title"] = ParagraphStyle("title", fontName="Sans-B", fontSize=26, leading=31, textColor=TXT)
ss["sub"] = ParagraphStyle("sub", fontName="Sans", fontSize=12, leading=16, textColor=TXT2)
ss["mono"] = ParagraphStyle("mono", fontName="Mono", fontSize=7.4, leading=9.6, textColor=TXT)
ss["bullet"] = ParagraphStyle("bullet", parent=ss["body"], leftIndent=11, bulletIndent=1, spaceAfter=2.5)

W = A4[0] - 36 * mm


def P(t, s="body"): return Paragraph(t, ss[s])
def B(t): return Paragraph(t, ss["bullet"], bulletText="•")
def M(t): return f"<font face='Mono'>{t}</font>"


def img(name, width=W):
    path = os.path.join(FIG, name)
    iw, ih = ImageReader(path).getSize()
    return Image(path, width=width, height=width * ih / iw)


def callout(title, text, kind="info"):
    edge, fill = {"info": (BLUE, T_BLUE), "good": (GOOD, T_GOOD), "warn": (WARN, T_WARN),
                  "crit": (CRIT, T_CRIT)}[kind]
    icon = {"info": "ℹ", "good": "✓", "warn": "⚠", "crit": "✗"}[kind]
    t = Table([[P(f"<b>{icon}  {title}</b><br/>{text}", "small")]], colWidths=[W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), fill),
                           ("LINEBEFORE", (0, 0), (0, -1), 3, edge),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return KeepTogether([t, Spacer(1, 7)])


def table(rows, widths, header=True, styles=()):
    data = [[c if not isinstance(c, str) else P(c, "cellb" if (header and i == 0) else "cell")
             for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
          ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), C("#ececec")), ("LINEBELOW", (0, 0), (-1, 0), 1, TXT2)]
    st += list(styles)
    t.setStyle(TableStyle(st))
    return t


STATUS = {"ok": ("✓", GOOD, T_GOOD), "warn": ("⚠", WARN, T_WARN),
          "bad": ("✗", CRIT, T_CRIT), "info": ("ℹ", BLUE, T_BLUE)}


def S(kind, text):
    ic, col, _ = STATUS[kind]
    return P(f"<font color='{col.hexval().replace('0x', '#')}'><b>{ic}</b></font> {text}", "cell")


def status_table(rows, widths):
    """Header row + rows whose non-first cells are (kind, text) tuples, shaded by status."""
    data, st = [rows[0]], []
    for r, row in enumerate(rows[1:], start=1):
        out = [row[0]]
        for c, cell in enumerate(row[1:], start=1):
            if isinstance(cell, tuple):
                out.append(S(*cell))
                st.append(("BACKGROUND", (c, r), (c, r), STATUS[cell[0]][2]))
            else:
                out.append(cell)
        data.append(out)
    return table(data, widths, styles=st)


# ----------------------------------------------------------------------------- scored decisions
def scored(title, criteria, options, note):
    wsum = sum(w for _, w in criteria)
    totals = [round(sum(w * s for (_, w), s in zip(criteria, sc)) / (5 * wsum) * 100) for _, sc, _ in options]
    best = max(totals)
    head = (["Option"] + [f"<font size='6.8'>{n}<br/><font color='#666666'>w={w}</font></font>" for n, w in criteria]
            + ["Score", "Comment"])
    seq = {1: C("#ffffff"), 2: C("#e6f0fc"), 3: C("#cce3fd"), 4: C("#9dc8f7"), 5: C("#6aabf1")}

    def ctr(txt, col="#191919"):
        return Paragraph(f"<para alignment='center'><font color='{col}'>{txt}</font></para>", ss["cell"])

    rows, st = [head], []
    for r, ((name, sc, com), tot) in enumerate(zip(options, totals), start=1):
        rows.append([f"<b>{name}</b>"] + [ctr(s) for s in sc]
                    + [ctr(f"<b>{tot}</b>", "white" if tot == best else "#191919"), com])
        for c, s in enumerate(sc, start=1):
            st.append(("BACKGROUND", (c, r), (c, r), seq[s]))
        if tot == best:
            n = len(sc)
            st += [("BACKGROUND", (0, r), (0, r), T_BLUE), ("BACKGROUND", (n + 1, r), (n + 1, r), BLUE),
                   ("BOX", (0, r), (-1, r), 1.2, BLUE)]
    n = len(criteria)
    cw = (W - 31 * mm - 12 * mm - 45 * mm) / n
    t = table(rows, [31 * mm] + [cw] * n + [12 * mm, 45 * mm], styles=st)
    return [KeepTogether([P(title, "h2"), t, P(note, "cap")])], [(o[0], tot) for o, tot in zip(options, totals)]


RATING = ("Rating 1 (poor) to 5 (excellent); darker cells mean higher ratings. "
          "Score = weighted mean scaled to 0-100.")

DEC_A = ("A. Connection and workflow layer",
         [("SO-100 now", 25), ("Clarity", 20), ("Persists", 20), ("Learn", 15), ("Effort", 10), ("Support", 10)],
         [("LeLab as-is", [2, 1, 3, 2, 4, 4], "Remembers ports but by kernel name (ttyACM4), so the saved value goes stale. SO-101 only."),
          ("Raw lerobot CLI", [5, 4, 1, 4, 3, 5], "Reliable, but you retype ports and ids every session."),
          ("phosphobot", [4, 2, 4, 2, 4, 3], "Already installed. Polished, but a separate stack with its own abstractions."),
          ("Fork / patch LeLab", [4, 3, 4, 4, 2, 2], "Fixes the UI, but the fork drifts quickly from a fast-moving repo."),
          ("RobotPlayground: thin layer over lerobot", [5, 5, 5, 5, 2, 3], "You own profiles + doctor; lerobot does the control. Recommended.")],
         RATING + " Clarity = failures are visible and explained. Persists = remembers config across reconnects. "
         "Support = maintained by others.")

DEC_B = ("B. Where to train policies",
         [("Cost", 20), ("Speed", 30), ("Setup", 15), ("HF fit", 10), ("Learn", 10), ("VLA scale", 15)],
         [("Laptop CPU", [5, 1, 5, 4, 2, 1], "Measured 6.4 s per step, so 100k steps takes about a week. Use only for smoke tests (10 steps)."),
          ("Colab free (T4)", [5, 2, 4, 3, 2, 1], "Session limits and disconnects. Fine for a tutorial run."),
          ("HF Jobs", [2, 4, 5, 5, 3, 4], "Smoothest (lerobot-train --job.target), but paid with your own money, not your credits."),
          ("Nebius L40S on demand", [4, 4, 3, 4, 5, 3], "About $1.55/h. Plenty for ACT and Diffusion Policy."),
          ("Nebius L40S preemptible", [5, 4, 2, 4, 5, 3], "About $0.74/h. Needs --resume=true and checkpoints."),
          ("Nebius H100 on demand", [3, 5, 3, 4, 5, 5], "About $4.50/h. Use for SmolVLA, pi0 or GR00T fine-tunes.")],
         "Prices: Nebius list prices as of Nov 2026 (third-party trackers and nebius.com/prices). Check the live page before you rent.")

DEC_C = ("C. Communication / transport",
         [("Needed now", 25), ("Simple", 25), ("To cloud", 20), ("Scale", 15), ("LeRobot fit", 15)],
         [("In-process USB (lerobot)", [5, 5, 1, 1, 5], "What teleop and record already use. Keep it for Phases 0-3."),
          ("LeRobot async inference (gRPC)", [4, 4, 5, 2, 5], "Built in: policy_server on Nebius, robot_client on your laptop. Phase 4."),
          ("Zenoh", [2, 3, 4, 5, 2], "Free, open source (Apache-2.0 / EPL-2.0). No official HF integration found. Phase 6."),
          ("ROS 2 (+ rmw_zenoh)", [1, 1, 3, 5, 2], "Powerful but heavy; a big detour from learning robot learning.")],
         "The top two are complementary, not competing: USB for local loops, gRPC for remote inference.")

DEC_D = ("D. Simulation",
         [("Runs here", 30), ("SO-100 model", 20), ("LeRobot fit", 20), ("Learn", 15), ("Setup", 15)],
         [("MuJoCo (+ MJLab)", [5, 5, 5, 4, 4], "CPU physics; the SO-ARM100 model is in MuJoCo Menagerie. Core of the sim twin."),
          ("URDF Studio (cloned)", [4, 4, 3, 4, 3], "Workbench on top of MuJoCo, PyBullet and Genesis. Use it to author and validate scenes, not as the physics engine."),
          ("PyBullet", [4, 4, 2, 2, 4], "Works, but the community has moved to MuJoCo."),
          ("Genesis", [2, 3, 3, 4, 3], "Falls back to CPU without CUDA; slow here. Try on Nebius."),
          ("Isaac Sim / Lab", [1, 4, 3, 5, 1], "Needs an RTX GPU. Only on a Nebius VM, much later.")],
         "URDF Studio and MuJoCo complement each other: author the scene in URDF Studio, run it in MuJoCo.")

DEC_GUI = ("GUI technology",
           [("Video + live", 20), ("Your skills", 20), ("Layout", 20), ("Shares core", 15), ("Effort", 15), ("Learn", 10)],
           [("Textual TUI (terminal)", [1, 3, 3, 5, 4, 3], "Fast to build, but cannot show camera video."),
            ("Gradio app", [4, 3, 2, 4, 5, 3], "Quickest web UI and HF-native, but layout and live state are hard to control."),
            ("Extend LeLab's React app", [4, 4, 3, 2, 3, 3], "Same stack you know, but inherits its SO-101 assumptions and hidden state."),
            ("Rerun viewer alone", [5, 2, 1, 3, 4, 3], "Excellent for streams; not built for configuration or control."),
            ("FastAPI + React/shadcn + embedded Rerun", [5, 5, 5, 5, 2, 5], "Your web stack (React, Vite, shadcn) over the same Python core as the CLI. Recommended.")],
           RATING + " Shares core = the GUI calls the same Python functions as the rp CLI, so it can never drift from it.")


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont("Sans", 7.2)
    canvas.setFillColor(TXT2)
    if doc.page > 1:
        canvas.drawString(18 * mm, A4[1] - 11 * mm, "RobotPlayground: project definition")
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 11 * mm, DATE)
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 12.5 * mm, A4[0] - 18 * mm, A4[1] - 12.5 * mm)
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{doc.page}")
    canvas.restoreState()


def build():
    s = []
    # ------------------------------------------------------------------ cover
    s += [Spacer(1, 30 * mm), P("RobotPlayground", "title"), Spacer(1, 4),
          P("Project definition: a reliable connection layer for SO-100 arms and cameras, "
            "with Hugging Face Hub, Nebius GPUs and simulation built in", "sub"),
          Spacer(1, 8),
          P(f"Prepared {DATE} from a live inspection of your laptop (hardware, kernel journal, LeRobot and "
            "LeLab state), a CPU benchmark, and current documentation.", "small"),
          Spacer(1, 14)]
    kpis = [("MX150 down", "PCIe link failed; gone since 3 Nov", CRIT, T_CRIT),
            ("348 ms", "1 camera, vision backbone, CPU", WARN, T_WARN),
            ("/dev/ttyACM4", "stale port saved by LeLab", CRIT, T_CRIT),
            ("2 serials", "unique per arm: stable names", GOOD, T_GOOD)]
    kt = Table([[P(f"<font size='13'><b>{a}</b></font><br/><font color='#666666'>{b}</font>", "cell")
                 for a, b, _, _ in kpis]], colWidths=[W / 4] * 4)
    kst = [("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
           ("LEFTPADDING", (0, 0), (-1, -1), 7)]
    for i, (_, _, e, f) in enumerate(kpis):
        kst += [("BACKGROUND", (i, 0), (i, 0), f), ("LINEABOVE", (i, 0), (i, 0), 3, e)]
    kt.setStyle(TableStyle(kst))
    s += [kt, Spacer(1, 14), P("Executive summary", "h2"),
          P("<b>What the project is.</b> RobotPlayground is a thin, transparent layer on top of LeRobot. It "
            "<b>remembers your hardware</b> (arms, cameras, calibration) as named profiles keyed to each "
            "device's USB serial number. It <b>explains connection failures</b> step by step (<i>rp doctor</i>) "
            "instead of hiding them. It turns the workflow into a few commands: record, push to the Hugging "
            "Face Hub, train on Nebius, run the policy back on the arm, and mirror it in a MuJoCo twin. A web "
            "GUI (section 5) sits on the same core and shows every check, command and running cost."),
          P("<b>Why LeLab doesn't see your robots.</b> The operating system level is healthy. The break is in "
            f"LeLab's saved state: it stores ports by kernel name, and its file says the follower is {M('/dev/ttyACM4')}, "
            "a device that did not exist. It is also hard-coded for SO-101 types and calibration folders, while "
            f"your files are SO-100 {M('so_follower/magnus_*.json')}."),
          P("<b>What runs where.</b> Your laptop is good for everything real-time and USB-bound: teleop, "
            "recording, calibration, MuJoCo, URDF Studio. Its GeForce MX150 <b>is a hardware fault</b>, not a "
            "disabled setting: the kernel journal shows its PCIe link failing from July and the card missing "
            "since 3 Nov (section 8). Train on <b>Nebius</b> (about $6-14 per ACT run), store and share on the "
            "<b>HF Hub</b> (free), and run large policies on Nebius through LeRobot's async inference. "
            "<b>Zenoh</b> is free but not needed until you have several machines.")]
    s.append(PageBreak())

    # ------------------------------------------------------------------ 1. machine
    s += [P("1. What your computer can do", "h1"),
          P("Everything below was measured on the machine, not assumed. The verdict column says what each "
            "finding means for this project.")]
    hw = [["Component", "Found", "Verdict for this project"],
          ["Model", "Dell Inspiron 15 7586 2-in-1, BIOS 1.16.0", ("info", "Ships with an MX150 in this CPU configuration")],
          ["CPU", "Intel i7-8565U, 4 cores / 8 threads, 15 W, about 151 GFLOPS measured (fp32 matmul)",
           ("warn", "Plenty for control loops and recording; slow for neural networks")],
          ["GPU", "Intel UHD 620 drives the display. GeForce MX150: PCIe link errors from July, absent since 3 Nov.",
           ("bad", "No working CUDA GPU. See section 8.")],
          ["RAM", "14 GB total; 4.5 GB available with your usual apps open",
           ("warn", "Enough, but close browser tabs while running record + sim")],
          ["Disk", "NVMe, 300 GB free. Your 3-episode test dataset is 26 MB.",
           ("ok", "About 5 MB per 30 s episode, so 100 episodes is about 0.5 GB")],
          ["USB topology", "Every device sits on the USB 2.0 root bus; the USB 3 bus is empty",
           ("warn", "Plug cameras into USB 3 ports and use MJPG, not YUYV")],
          ["Arm adapters", "2x WCH CH343 (1a86:55d3), serials 5B14033769 and 5876042951",
           ("ok", "Unique serials give stable names (/dev/serial/by-id/...)")],
          ["Camera", "Integrated 720p webcam, MJPG 1280x720 at 30 fps, YUYV up to 640x480",
           ("ok", "Usable as a scene camera; add a wrist camera later")],
          ["Permissions", "In the dialout group; brltty installed but inactive; Secure Boot off",
           ("ok", "Not the cause of the detection problem")],
          ["Software", "Ubuntu 25.10, Docker 29.4, uv, conda env 'lerobot' (lerobot 0.5.2, torch 2.10 CUDA 12.8 build), HF token present",
           ("info", "Ready. That torch build could not use a Pascal GPU anyway.")]]
    s.append(status_table(hw, [24 * mm, 74 * mm, W - 98 * mm]))
    s += [Spacer(1, 6), img("f1_latency.png"),
          P("Figure 1. Measured CPU latencies against two budgets. Green would fit a 33 ms per-step budget "
            "(nothing does). Amber is feasible only with action chunking, where the policy plans 100 steps at "
            "once and inference has about 3 s. Red is not feasible locally. The hatched bar is an estimate.", "cap")]
    s.append(PageBreak())

    s += [P("Workload placement: laptop vs. Nebius vs. Hugging Face", "h2"),
          P("Each cell says whether that location suits the task. This matrix answers \"what should run where\".")]
    pm = [["Task", "Your laptop", "Nebius (GPU VM)", "HF Hub / Spaces"],
          ["Teleoperation, leader to follower", ("ok", "Must be local (USB, under 10 ms)"), ("bad", "-"), ("bad", "-")],
          ["Calibration, rp doctor, device profiles", ("ok", "Local by nature"), ("bad", "-"), ("bad", "-")],
          ["Recording datasets (2 cams, 640x480, MJPG)", ("ok", "Yes. Expect a pause while each episode's video encodes."), ("bad", "-"), ("bad", "-")],
          ["Storing, versioning, sharing datasets", ("warn", "Local cache only"), ("warn", "Temporary disk"), ("ok", "Free dataset repos")],
          ["Browsing episodes", ("warn", "rerun viewer"), ("bad", "-"), ("ok", "LeRobot dataset visualizer Space")],
          ["Training ACT / Diffusion Policy", ("bad", "About 7+ days"), ("ok", "2-6 h, roughly $3-14"), ("warn", "HF Jobs: paid by you")],
          ["Fine-tuning SmolVLA / pi0 / GR00T", ("bad", "No"), ("ok", "H100 recommended"), ("warn", "HF Jobs")],
          ["Running ACT on the real arm", ("warn", "About 1.2 s per chunk; try it first"), ("ok", "Async policy server"), ("bad", "Latency, cost")],
          ["Running VLAs on the real arm", ("bad", "No"), ("ok", "Async policy server"), ("bad", "-")],
          ["MuJoCo twin, single scene", ("ok", "CPU physics is fine"), ("warn", "Headless only"), ("bad", "-")],
          ["URDF Studio authoring", ("ok", "Core app + MuJoCo"), ("bad", "-"), ("bad", "-")],
          ["Parallel sim / RL (MJX, Isaac Lab)", ("bad", "Needs a GPU"), ("ok", "Later phase"), ("bad", "-")],
          ["Project page / demo videos", ("bad", "-"), ("bad", "-"), ("ok", "Free CPU Space")]]
    s.append(status_table(pm, [48 * mm] + [(W - 48 * mm) / 3] * 3))
    s += [Spacer(1, 8),
          callout("Rule of thumb",
                  "<b>Anything touching USB or needing under 50 ms stays on the laptop. Anything that needs a GPU "
                  "for more than a few minutes goes to Nebius. Anything you want to keep or share goes to the HF "
                  "Hub.</b> The Hub is the meeting point: Nebius never talks to your laptop except for the live "
                  "inference loop.", "good")]
    s.append(PageBreak())

    # ------------------------------------------------------------------ 2. diagnosis
    s += [P("2. Why LeLab doesn't detect your arms", "h1"),
          P(f"LeLab is a FastAPI + React wrapper around LeRobot. Per its own architecture notes it is hard-coded "
            f"for {M('so101_leader')} / {M('so101_follower')}, remembers last-used ports in "
            f"{M('~/.cache/huggingface/lerobot/ports/')}, and pins LeRobot v0.7.0. Comparing that with what is "
            "on disk explains the failure:"),
          img("f2_chain.png"),
          P("Figure 2. The connection chain from USB plug to a working robot object. Each step's status comes "
            "from evidence on your machine (kernel log, cache files, installed packages).", "cap")]
    ev = [["#", "Finding", "Evidence on your machine", "Fix"],
          ["5", "<b>Stale saved port</b>", f"{M('ports/follower_port.txt = /dev/ttyACM4')}; kernel log: ttyACM0, ttyACM1",
           f"Never store ttyACM numbers. Store the USB serial and resolve it to {M('/dev/serial/by-id/usb-1a86_USB_Single_Serial_&lt;serial&gt;-if00')} at connect time."],
          ["4", "Kernel names change", "ttyACM numbers follow plug order; one adapter re-enumerated 3 times within 3 min (probably replugs during find-port)",
           f"udev rule: {M('SYMLINK+=&quot;so_follower&quot;')} matched on {M('ATTRS{serial}')}"],
          ["6", "Robot type mismatch", "Your dataset: robot_type = so_follower, repo name so100Test. LeLab: SO-101 only.",
           f"Use lerobot types {M('so100_follower / so100_leader')} directly (same driver in 0.5.2)."],
          ["7", "Calibration not found", f"{M('calibration/robots/so_follower/magnus_follower.json')} vs LeLab's {M('so101_follower/')}",
           "Profile stores calibration id + path explicitly; doctor checks that the file exists."],
          ["8", "Two LeRobot versions", "conda env: 0.5.2; LeLab's own uv tool env: 0.7.0",
           "Pin one LeRobot version per project and record it in the profile."]]
    s.append(table(ev, [7 * mm, 30 * mm, 62 * mm, W - 99 * mm], styles=[("BACKGROUND", (0, 1), (-1, 1), T_CRIT)]))
    s += [Spacer(1, 6),
          callout("Phase 0 quick fix (about 10 minutes, before writing any code)",
                  f"Plug both arms in, then run {M('ls -l /dev/serial/by-id/')}. It lists one link per adapter, "
                  f"named after its serial. Pass those paths as {M('--robot.port')} and {M('--teleop.port')}; they "
                  "survive replugs. Then decide which serial is the leader (unplug one, see which disappears) and "
                  "write it down.", "warn")]
    s.append(PageBreak())

    # ------------------------------------------------------------------ 3. project definition
    s += [P("3. Project definition", "h1"),
          P("<b>Problem.</b> Connecting arms and cameras is stateless and opaque. Every session starts by "
            "rediscovering ports and retyping arguments, and the GUI hides where things fail. The cloud pieces "
            "(Hub, GPUs) are separate manual workflows."),
          P("<b>Goal.</b> One transparent tool that turns \"plug in\" into \"robot ready\" in one command, and "
            "\"I have demonstrations\" into \"a trained policy is driving my arm\" in a few commands, while you "
            "learn how each layer works."),
          P("Goals and measurable success criteria", "h2")]
    gc = [["Goal", "Done when (acceptance criterion)"],
          ["Reconnect", f"After unplugging and replugging in any order, {M('rp up teleop')} starts teleop in under 30 s with no arguments."],
          ["Diagnose", f"{M('rp doctor')} names the failing step (USB, driver, permission, port busy, motors, power, calibration, camera) and prints a fix."],
          ["Share", f"{M('rp record')} then {M('rp push')} puts a dataset on the Hub that opens in the dataset visualizer."],
          ["Train", f"{M('rp train --on nebius')} starts a VM, trains, pushes the checkpoint to the Hub, and <b>stops the VM</b>."],
          ["Deploy", "The trained policy controls the follower through async inference, with success rate logged over 10 trials."],
          ["Simulate", "The MuJoCo SO-100 twin mirrors the real arm's joint states live and replays any Hub episode."],
          ["See", "The GUI shows every check, command and running cost that the CLI produces (section 5)."]]
    s.append(table(gc, [24 * mm, W - 24 * mm]))
    s += [Spacer(1, 6), P("Non-goals (to protect your time)", "h2"),
          B("Recreating LeLab. The GUI comes after the CLI core works, and only renders what the core does."),
          B("Replacing LeRobot's drivers, policies or dataset format. Wrap them instead."),
          B("ROS 2, and Zenoh before Phase 6."),
          P("How it fits with your Modern-Robot-Learning repo", "h2"),
          P("Your <i>Modern-Robot-Learning</i> roadmap (the SO-100 chess player) already lists MuJoCo, LeRobot, "
            "LeLab, the Hub and W&amp;B. <b>RobotPlayground is the infrastructure underneath it.</b> It replaces "
            "the LeLab line of that stack. Keep two repos: tooling here, task and policy research there."),
          KeepTogether([P("A device profile: the file that ends every fresh start", "h2"),
                        Preformatted(
                            "# ~/.robotplayground/profiles.yaml\n"
                            "lerobot_version: 0.5.2\n"
                            "robots:\n"
                            "  follower:\n"
                            "    type: so100_follower\n"
                            "    match: { usb_serial: \"5B14033769\" }   # which arm is which: confirm with rp doctor\n"
                            "    calibration: magnus_follower\n"
                            "  leader:\n"
                            "    type: so100_leader\n"
                            "    match: { usb_serial: \"5876042951\" }\n"
                            "    calibration: magnus_leader\n"
                            "cameras:\n"
                            "  front: { match: { usb_id: \"0c45:671b\" }, width: 640, height: 480, fps: 30, fourcc: MJPG }\n"
                            "  wrist: { match: { v4l_path: \"pci-0000:00:14.0-usb-0:2:1.0\" }, fourcc: MJPG }  # cams often lack serials\n"
                            "hub:   { user: cuycorp, private: false }\n"
                            "cloud: { provider: nebius, gpu: l40s, preemptible: true, max_hours: 6 }\n", ss["mono"]),
                        P("The serial-to-role mapping is a placeholder: nothing on disk records which adapter is "
                          "the leader, which is exactly the fact the profile exists to capture.", "cap")])]
    s.append(PageBreak())

    # ------------------------------------------------------------------ 4. architecture
    s += [P("4. Architecture", "h1"), img("f3_arch.png"),
          P("Figure 3. Three tiers with one job each. Arrows: blue = data, orange = models, violet = live "
            "control. The numbers follow the loop: record locally, push to the Hub, train on Nebius, push the "
            "checkpoint back; the policy server loads it from the Hub and closes the loop on the real arm.", "cap"),
          P("Modules", "h2")]
    mods = [["Module", "Responsibility", "Builds on"],
            ["<b>registry</b>", f"Discovers serial ports and cameras (sysfs / pyudev). Matches them to profiles by USB serial, falling back to physical port path. Saves to {M('~/.robotplayground/profiles.yaml')}.", "pyudev, pyserial"],
            ["<b>doctor</b>", "An ordered check list. Each check returns pass/fail, evidence and a fix hint.", "lerobot FeetechMotorsBus (ping, read voltage)"],
            ["<b>session</b>", f"{M('rp up teleop | record | replay')}. Builds lerobot configs from a profile: no flags to remember.", "lerobot teleoperate / record APIs"],
            ["<b>hub</b>", "Push and pull datasets and models, write dataset and model cards, tag versions.", "huggingface_hub, LeRobotDataset"],
            ["<b>cloud</b>", "Starts a Nebius VM from a template, runs the lerobot-gpu container with HF_TOKEN, streams logs, always tears down.", "Nebius CLI / API, Docker"],
            ["<b>remote</b>", "Starts policy_server on the VM and robot_client locally over an SSH tunnel; logs latency.", "lerobot.async_inference"],
            ["<b>sim</b>", "Loads the SO-100 MJCF, mirrors live joint states, replays Hub episodes, imports URDF Studio scenes.", "mujoco, URDF Studio"],
            ["<b>gui</b>", "FastAPI routes over the modules above + a React/shadcn front end; Rerun for streams. No logic of its own.", "FastAPI, React, shadcn/ui, rerun-sdk"]]
    s.append(table(mods, [20 * mm, W - 70 * mm, 50 * mm]))
    s.append(PageBreak())

    # ------------------------------------------------------------------ 5. GUI
    s += [P("5. What the GUI should look like", "h1"),
          P("LeLab's problem was not that it had a GUI; it was that the GUI <b>hid the chain</b>: when something "
            "failed you saw a missing device, not the failing step. RobotPlayground's GUI follows four rules:"),
          B("<b>Evidence, not spinners.</b> Every device shows the connection-chain checks with pass/fail; the raw "
            "command and output are one click away."),
          B("<b>Show the command.</b> Every action displays the exact lerobot command it runs, so the GUI teaches "
            "the CLI instead of replacing it."),
          B("<b>Money is always visible.</b> A Nebius status chip sits on every screen; a running VM turns it amber "
            "and shows the hourly price and a stop button."),
          B("<b>One core.</b> The GUI calls the same Python functions as the rp CLI, so the two can never disagree."),
          Spacer(1, 4), img("f8_gui_devices.png", W * 0.94),
          P("Figure 8. Devices screen, the home page. The leader arm shows a busy port and the fix in place; an "
            "unknown adapter waits in the tray to be assigned. Magenta numbers refer to the table below.", "cap")]
    s.append(PageBreak())
    s += [img("f9_gui_session_train.png"),
          P("Figure 9. Session (recording) and Train screens. Live video and joint data stream through an "
            "embedded Rerun viewer; the Train screen shows that the VM teardown is armed before you can start "
            "a job.", "cap")]
    co = [["#", "Element", "Why it is there"],
          ["1", "LeRobot version + profile in the top bar", "Version drift was one of LeLab's failure causes; it is never hidden."],
          ["2", "Nebius status chip", "Green with no VM; amber with the live price when a VM runs."],
          ["3", "Per-check results on each device card", "The failing link is named with its evidence (here: fuser found PID 4121)."],
          ["4", "Fix button next to the failure", "Runs the same code as rp doctor --fix; nothing GUI-only."],
          ["5", "Unassigned devices tray", "A new adapter or camera is shown, assigned to a role in one click, and saved to the profile."],
          ["6", "Doctor log", "The raw commands and outputs behind every check (lsusb, fuser, by-id links)."],
          ["7", "Leader vs follower joint bars", "A follower bar turns red when tracking error exceeds 5%: catches calibration or torque problems while recording."],
          ["8", "Exact command panel", "Copy it into a terminal to reproduce the run; this is how the GUI teaches the CLI."],
          ["9", "Running-VM banner", "GPU type and hourly price while anything runs on Nebius."],
          ["10", "Teardown guard", "Auto-stop and a hard time limit must be armed before a job can start."],
          ["11", "Stop VM", "Always one click away, on every Train view."]]
    s.append(table(co, [8 * mm, 52 * mm, W - 60 * mm]))
    flow, _ = scored(*DEC_GUI)
    s += flow
    s.append(callout("When to build it",
                     "After P2 (record + Hub) works from the CLI. Build the screens in phase order: Devices (P1), "
                     "Session (P2), Train (P3/P4), Sim (P5). Each screen is a thin view over a module that already "
                     "has tests.", "info"))
    s.append(Spacer(1, 10))

    # ------------------------------------------------------------------ 6. comparisons
    s += [P("6. Comparing the alternatives", "h1"),
          P("Each decision is scored against weighted criteria that reflect your goals: SO-100 must work, "
            "troubleshooting must be visible, configuration must persist, and the project should teach you robot "
            "learning. Figure 4 summarises the four scored decisions; the tables give the detail."),
          img("f4_scores.png"),
          P("Figure 4. Weighted scores per decision (0-100). For transport, the top two are used together "
            "(USB locally, gRPC for remote inference).", "cap")]
    for dec in (DEC_A, DEC_B, DEC_C, DEC_D):
        flow, _ = scored(*dec)
        s += flow
    s += [P("E. Hugging Face: what to use for what (not scored, mostly free)", "h2")]
    hf = [["Service", "Use it for", "Cost", "Verdict"],
          ["Hub dataset repos", "Every recorded dataset (LeRobotDataset v3, as you already use)", "Free (public)", ("ok", "Core")],
          ["Hub model repos", "Policy checkpoints and model cards (push_to_hub from training)", "Free (public)", ("ok", "Core")],
          ["LeRobot dataset visualizer Space", "Browsing your episodes in the browser; nothing to host", "Free", ("ok", "Use")],
          ["Your own CPU Space", "Project page, demo videos, dataset cards", "Free CPU Basic (sleeps when idle)", ("ok", "Nice to have")],
          ["ZeroGPU Space", "Small public demos; daily quota (5 min free, 40 min PRO, per current docs)", "Free / PRO", ("warn", "Not for robot control")],
          ["Paid GPU Space / HF Jobs", "Training or always-on inference", "Hourly, your money", ("warn", "Nebius credits cover this")]]
    s.append(status_table(hf, [38 * mm, 62 * mm, 34 * mm, W - 134 * mm]))
    s += [Spacer(1, 6),
          callout("\"Upload to a Hugging Face Space\": a clarification",
                  "Datasets and models go to <b>Hub repositories</b> (huggingface.co/datasets/...). A <b>Space</b> "
                  "is a hosted app. You push data to repos and, optionally, show it in a Space.", "info")]
    s.append(PageBreak())

    # ------------------------------------------------------------------ 7. Nebius + Zenoh
    s += [P("7. Using your Nebius credits well", "h1"), img("f5_training.png"),
          P("Figure 5. Estimated wall-clock time and cost for one ACT run (100k steps, batch 8). GPU ranges come "
            "from the LeRobot docs' \"a few hours on an A100-class GPU\" and the Nov 2026 Nebius price list. The "
            "laptop bar is a measured lower bound. Treat GPU figures as estimates until your first run.", "cap")]
    nb = [["Do", "Why"],
          [f"Smoke-test locally first ({M('--steps=10')} on CPU)", "Catches config errors for free before you rent a GPU"],
          [f"Use the {M('huggingface/lerobot-gpu')} Docker image on the VM", "Same container every time; no CUDA setup by hand"],
          [f"Pass {M('HF_TOKEN')} as an env var; never bake it into the image", "The VM only ever talks to the Hub"],
          ["Use L40S for ACT / Diffusion Policy, H100 for VLAs", "ACT does not need H100 memory; save credits"],
          [f"Use preemptible VMs with {M('--resume=true')} and checkpoints every 5k steps", "About half the price; the interruption risk is handled"],
          ["<b>Always tear the VM down from the script, in a finally block</b>", "<b>An idle H100 left on overnight costs about $36 of credits</b>"],
          ["Check credit expiry and region", "Credits often expire; region affects RTT for live inference"]]
    s.append(table(nb, [80 * mm, W - 80 * mm], styles=[("BACKGROUND", (0, 6), (-1, 6), T_CRIT)]))
    s += [Spacer(1, 8), P("Zenoh: should you use it?", "h2")]
    zn = [["Question", "Answer"],
          ["Is it free?", ("ok", f"Yes. Open source, dual Apache-2.0 / EPL-2.0. {M('pip install eclipse-zenoh')}.")],
          ["Is it integrated with Hugging Face?", ("warn", "No official HF or LeRobot integration found in current docs. Community bridges exist (e.g. lerobot-robot-ros2-zenoh for ROBOTIS arms via ROS 2).")],
          ["What would it give you?", ("info", "Pub/sub with automatic discovery across laptop, Raspberry Pi and cloud; one bus for many robots and cameras.")],
          ["Do you need it now?", ("bad", "No. LeRobot's gRPC async inference already covers laptop to Nebius. Revisit when a second computer or robot joins (Phase 6).")]]
    s.append(status_table(zn, [45 * mm, W - 45 * mm]))
    s.append(PageBreak())

    # ------------------------------------------------------------------ 8. NVIDIA MX150
    s += [P("8. Your NVIDIA GeForce MX150", "h1"),
          P("Your laptop is a Dell Inspiron 15 7586, which in this CPU configuration ships with a GeForce MX150 "
            "(Pascal GP108, 2 GB GDDR5) next to the Intel UHD 620. Your shell history confirms it was visible "
            f"here: on 4 Sep you ran {M('lspci | grep -i nvidia')} right after creating PHYSICAL_SETUP.md. "
            "The question was how to activate it. The kernel journal (103 boots since July) answers it:"),
          img("f7_gpu_history.png"),
          P("Figure 7. For each boot: whether the MX150 appeared on the PCI bus, and how many PCIe receive errors "
            "its slot logged. Built from journalctl by scripts/gpu/gpu_health.py.", "cap"),
          callout("Can it be activated? Not with software, as things stand",
                  f"In the boots where it appeared, the kernel repeatedly logged {M('broken device, retraining non-functional downstream link at 2.5GT/s')} "
                  f"and physical-layer {M('RxErr')} receive errors on its root port (up to 4,954 in one boot). Since "
                  "3 Nov the card is gone in all 26 boots, and the firmware no longer even enables the PCIe slot "
                  "it hangs on. A driver binds to a device the hardware presents; here the hardware presents "
                  "none. This pattern (a degrading link, then disappearance) is typical of a failing GPU or "
                  "failing solder joints under it.", "crit")]
    st8 = [["Step", "Who", "What it does"],
           ["1. Power drain", "You", "Shut down, unplug the charger, hold the power button 30 s, boot on AC power. Resets the embedded controller's power state; it sometimes brings a dropped GPU back."],
           ["2. BIOS defaults", "You", "F2 at boot, Load Defaults, save. Undoes any setting that hides the slot."],
           ["3. Dell ePSA diagnostics", "You", "F12 at boot, Diagnostics. Tests the video hardware and gives an error code you can quote to Dell."],
           ["4. setup_mx150.sh", "Script (sudo)", f"Refuses while the card is missing. If it is back: installs {M('nvidia-driver-580')} (not the -open variant), sets {M('prime-select on-demand')}."],
           ["5. setup_mx150.sh --verify", "Script", f"After reboot: {M('nvidia-smi')}, a separate venv with {M('torch&lt;2.15')} from the cu126 index, a CUDA matmul test."]]
    s.append(KeepTogether([P("What you can try (in order)", "h2"), table(st8, [34 * mm, 22 * mm, W - 56 * mm])]))
    sw = [["Layer", "Constraint", "Effect"],
          ["Driver", ("warn", "NVIDIA branch 580 is the last with Pascal support; 590+ dropped it"), ("info", "Pin nvidia-driver-580; never the -open modules (Turing+ only)")],
          ["PyTorch", ("warn", "CUDA 12.8+ wheels dropped sm_61; cu126 is the last build, and PyTorch 2.15 stops publishing it"), ("info", "Separate env with torch&lt;2.15 from the cu126 index")],
          ["Your lerobot env", ("bad", "torch 2.10 + CUDA 12.8 cannot use the MX150"), ("info", "Keep it as is; it is your CPU env")],
          ["Precision", ("warn", "No tensor cores, no bf16"), ("info", "fp32 / fp16 only; many VLA recipes assume bf16")],
          ["Memory", ("warn", "2 GB VRAM"), ("info", "Inference of small policies only")]]
    s.append(KeepTogether([P("Software constraints if it comes back", "h2"),
                           status_table(sw, [24 * mm, 75 * mm, W - 99 * mm])]))
    s += [P("What it would be good for (if it returns)", "h2")]
    use = [["Use", "On the MX150", "Note"],
           ["ACT inference on the real arm", ("warn", "Roughly 4-7x faster than your CPU (estimate)"), "But an unstable link can drop the GPU mid-episode: test off-robot first"],
           ["Smoke-test training on CUDA", ("ok", "Yes, small batches"), "Checks GPU code paths before paying for Nebius"],
           ["Full ACT / Diffusion training", ("bad", "No"), "2 GB and about 1 TFLOPS: Nebius is far cheaper per run in time"],
           ["SmolVLA inference", ("warn", "Barely fits in fp16; slow"), "No bf16 support"],
           ["pi0, GR00T, Isaac Sim", ("bad", "No"), "Need 16 GB+ and RTX features"],
           ["MuJoCo / URDF Studio display", ("bad", "No gain"), "The Intel GPU drives the screen either way"],
           ["Dataset video encoding", ("bad", "No"), "GP108 has no NVENC video encoder"]]
    s.append(status_table(use, [45 * mm, 55 * mm, W - 100 * mm]))
    s += [Spacer(1, 6),
          callout("Recommendation",
                  "Run steps 1-3 once; they are free. If the card stays missing, do not pay for a repair: a "
                  "motherboard replacement costs more than a 2 GB Pascal GPU is worth, and Nebius already covers "
                  "every GPU task in this project. If you later want a GPU on your desk, the meaningful step up is "
                  "a desktop with an RTX-class card (12 GB or more).", "good")]
    s.append(PageBreak())

    # ------------------------------------------------------------------ 9. roadmap
    s += [P("9. Roadmap", "h1"), img("f6_roadmap.png"),
          P("Figure 6. Phases, with diamonds at each acceptance criterion. Simulation (aqua) and the GUI (pink) "
            "run alongside the main line.", "cap")]
    rm = [["Phase", "You will learn", "Deliverable"],
          ["P0", "Linux device model: USB, udev, sysfs, by-id links", "udev rules + documented leader/follower serials"],
          ["P1", "Feetech bus protocol, calibration, a clean CLI", "registry + doctor + rp up teleop"],
          ["P2", "LeRobotDataset v3, video encoding, Hub repos", "50 episodes of one task on the Hub"],
          ["P3", "Training loops, ACT, GPU cost discipline", "First checkpoint trained on Nebius, VM auto-stopped"],
          ["P4", "Action chunking, latency, async inference", "Policy runs on the real arm; success rate measured"],
          ["GUI", "FastAPI, React/shadcn over a Python core, Rerun streams", "Devices, Session, Train screens"],
          ["P5", "MJCF / URDF, physics, sim-to-real gaps", "Live MuJoCo twin + URDF Studio scene"],
          ["P6", "Distributed robotics middleware", "Zenoh bridge, only if a second device appears"]]
    s.append(table(rm, [14 * mm, 80 * mm, W - 94 * mm]))
    s += [P("Agent setup in the repository", "h2")]
    ag = [["File", "Purpose"],
          [M("CLAUDE.md"), "Project rules for Claude Code: where work runs, architecture rules, environment facts, pointers to the skills."],
          [M(".claude/skills/so-arm-connect"), "The connection chain with this machine's verified device facts (serials, paths, calibration)."],
          [M(".claude/skills/lerobot-workflow"), "Record, push, train (Nebius runbook) and deploy (async inference), with flags verified against LeRobot 0.5.2."],
          [M("huggingface-skills") + " plugin", "Official Hugging Face skills (hf CLI, Spaces, datasets, Trackio), enabled for this project only."],
          [M("scripts/gpu/"), "gpu_health.py (journal-based MX150 report) and setup_mx150.sh (driver + CUDA check if the card returns)."]]
    s.append(table(ag, [60 * mm, W - 60 * mm]))
    s += [P("Decisions only you can make", "h2"),
          B("<b>Exact arm version.</b> Are both arms SO-100 (your dataset is named so100Test), or is the leader an SO-101?"),
          B("<b>Nebius credit amount and expiry.</b> These decide L40S vs H100 and how many experiments you can afford."),
          B("<b>First task.</b> A simple pick-and-place, or straight to a chess-piece move? Simpler first is recommended."),
          B("<b>Second camera.</b> A USB wrist camera noticeably improves manipulation policies. Plug it into a USB 3 port."),
          P("Sources", "h2"),
          P("LeLab docs: huggingface.co/docs/lerobot/en/lelab and github.com/huggingface/leLab. LeRobot async inference: "
            "huggingface.co/docs/lerobot/async; huggingface.co/blog/async-robot-inference. HF Jobs: "
            "huggingface.co/docs/lerobot/en/hardware_guide. ZeroGPU: huggingface.co/docs/hub/spaces-zerogpu. Nebius: "
            "nebius.com/prices (via markaicode.com and computeprices.com trackers, Nov 2026). Zenoh: "
            "projects.eclipse.org/projects/iot.zenoh; pypi.org/project/eclipse-zenoh; discourse.openrobotics.org "
            "(lerobot-robot-ros2-zenoh). MX150: notebookcheck.net and Consumer Reports spec pages for the Inspiron "
            "15 7586; NVIDIA 580 as last Pascal branch (tomshardware.com, NVIDIA Unix deprecation schedule); PyTorch "
            "sm_61 support (dev-discuss.pytorch.org notices on CUDA 12.8 and on cu126 ending with 2.15). Machine "
            "facts: lscpu, lsusb, lspci, journalctl -k (103 boots), dmidecode via sysfs, v4l2-ctl, zsh history, and "
            "a PyTorch CPU benchmark.", "small")]

    doc = BaseDocTemplate(OUTPDF, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=17 * mm, bottomMargin=16 * mm,
                          title="RobotPlayground: project definition", author="RobotPlayground")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width,
                                                             doc.height, id="f")], onPage=on_page)])
    doc.build(s)


if __name__ == "__main__":
    F.fig_latency(); F.fig_chain(); F.fig_arch(); F.fig_training(); F.fig_roadmap()
    G.fig_gpu_history(); G.fig_gui_devices(); G.fig_gui_session_train()
    F.fig_scores([(d[0], scored(*d)[1]) for d in (DEC_A, DEC_B, DEC_C, DEC_D)])
    build()
    print("wrote", os.path.normpath(OUTPDF))
