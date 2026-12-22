"""The six GUI screens, drawn as real HTML so the layout can be lifted into React later."""
from lib import arm, camera_view, chip, icon, tag

TABS = [("usb", "Devices"), ("play", "Session"), ("database", "Data"),
        ("graduation-cap", "Train"), ("box", "Sim"), ("stethoscope", "Doctor log")]


def frame(active, strip, body):
    tabs = "".join(f'<div class="tab{" on" if t == active else ""}">{icon(i, 14)}{t}</div>' for i, t in TABS)
    chips = "".join(f'<div class="sys"><span>{name}</span>{chip(k, v)}</div>' for name, k, v in strip)
    return f"""<div class="app">
      <div class="top"><div class="logo">{icon("bot", 18, "#257de0")}<b>RobotPlayground</b></div>
        <div class="robot"><span>Robot</span><b>so100-fc</b>{icon("chevron-right", 12)}</div><div class="strip">{chips}</div></div>
      <div class="tabs">{tabs}</div><div class="screen">{body}</div></div>"""


def row(ic, label, why, value, status="", tags=""):
    return (f'<div class="drow"><div class="di">{icon(ic, 15, "#5b6570")}</div>'
            f'<div class="dl"><b>{label}</b><span>{why}</span></div>'
            f'<div class="dv">{value}{tags}</div><div class="ds">{status}</div></div>')


def btn(text, ic=None, kind=""):
    return f'<span class="btn {kind}">{icon(ic, 13) if ic else ""}{text}</span>'


def panel(title, body, ic=None, right="", sub="", cls=""):
    return (f'<div class="panel {cls}"><div class="ph">{icon(ic, 15, "#257de0") if ic else ""}<b>{title}</b>'
            f'<span class="sub">{sub}</span><span class="sp"></span>{right}</div>{body}</div>')


# ------------------------------------------------------------------ 1. Devices
def devices():
    strip = [("Arms", "y", "1 of 2 ready"), ("Hugging Face", "g", "Connected"), ("Nebius", "y", "Add key file")]
    leader = panel(
        "Leader arm", row("cpu", "USB adapter", "Chip that links this arm to the laptop", "WCH CH343", tags=tag("USB ID 1a86:55d3"))
        + row("fingerprint", "Serial number", "Unique to this arm. How we recognise it", "5876042951", chip("g", "Matched"))
        + row("plug", "Current port", "Changes at every replug, so never saved", "/dev/ttyACM1", chip("g", "Free"))
        + row("settings", "Motors", "6 servos, one per joint", "6 of 6 answer", chip("g", "Ready"))
        + row("zap", "Power", "Voltage the servos report", "7.4 V", chip("g", "Normal"))
        + row("ruler", "Calibration", "Saved joint limits for this arm", "so100-fc.json", chip("g", "Loaded")),
        "hand", chip("g", "Ready"), "You move this one by hand", "dev")
    follower = panel(
        "Follower arm", row("cpu", "USB adapter", "Chip that links this arm to the laptop", "WCH CH343", tags=tag("USB ID 1a86:55d3"))
        + row("fingerprint", "Serial number", "Unique to this arm. How we recognise it", "5B14033769", chip("g", "Matched"))
        + row("plug", "Current port", "Changes at every replug, so never saved", "/dev/ttyACM2", chip("g", "Free"))
        + row("settings", "Motors", "6 servos, one per joint", "0 of 6 answer", chip("r", "No reply"))
        + row("zap", "Power", "Voltage the servos report", "No reading", chip("y", "Switch on"))
        + '<div class="fix">' + icon("hand", 16) + "<div><b>Your step: switch on the follower's power supply.</b> USB works, but no servo "
          "answers. USB powers only the adapter; the servos need their own supply.</div>" + btn("Check again", "refresh-cw", "pri") + "</div>",
        "bot", chip("y", "Needs your step"), "Copies the leader, or runs a policy", "dev")
    cam = panel(
        "Front camera", '<div class="camrow">' + camera_view(150, 112) + '<div style="flex:1">'
        + row("camera", "Model", "What the policy will see", "Built-in webcam", tags=tag("USB ID 0c45:671b"))
        + row("monitor", "Picture", "Size, speed and format", "640 × 480 · 30 fps · MJPG", chip("g", "Live")) + "</div></div>",
        "camera", chip("g", "Ready"), "Watches the table", "dev")
    other = panel(
        "Other things plugged in",
        '<div class="item">' + icon("circle-help", 18, "#9a6a00") + "<div><b>New camera</b><span>We have not seen this one before. What is it?</span></div>"
        + btn("Wrist camera", None, "sm") + btn("Ignore", None, "sm") + chip("y", "Pick a role") + "</div>"
        '<div class="item">' + icon("smartphone", 18, "#5b6570") + "<div><b>Android phone</b><span>Not a robot part. It is using /dev/ttyACM0, the name an "
        "arm had last week.</span></div>" + chip("n", "Ignored") + "</div>", "scan-search", "", "Found on USB, not part of so100-fc", "dev")
    return frame("Devices", strip, f'<div class="g2">{leader}{follower}{cam}{other}</div>'
                 f'<div class="bar">{btn("Start teleoperation", "joystick", "dis")}<span>Available when both arms are green.</span>'
                 f'<span class="sp"></span>{btn("Run all checks", "stethoscope")}{btn("Save as so100-fc", "save")}</div>')


# ------------------------------------------------------------------ 2. Session
JOINTS = [("Base turn", "shoulder_pan", 52, 53), ("Shoulder", "shoulder_lift", 38, 37), ("Elbow", "elbow_flex", 71, 70),
          ("Wrist bend", "wrist_flex", 45, 44), ("Wrist turn", "wrist_roll", 50, 50), ("Gripper", "gripper", 22, 30)]


def session():
    strip = [("Arms", "g", "2 of 2 ready"), ("Hugging Face", "g", "Connected"), ("Nebius", "r", "Not running · $0/h")]
    joints = "".join(
        f'<div class="jr"><div class="jn"><b>{n}</b><span>motor {i} · {m}</span></div><div class="jb"><i style="width:{f}%"></i>'
        f'<u style="left:{l}%"></u></div><div class="jv">{abs(l - f)}%</div><div>{chip("g", "Follows") if abs(l - f) < 5 else chip("r", "Lagging")}</div></div>'
        for i, (n, m, l, f) in enumerate(JOINTS, 1))
    checks = "".join(f'<div class="ck">{chip("g", a)}<span>{b}</span></div>' for a, b in
                     [("Leader arm", "connected and calibrated"), ("Follower arm", "connected and calibrated"),
                      ("Front camera", "30 frames per second"), ("Wrist camera", "30 frames per second"), ("Disk", "300 GB free")])
    modes = ('<div class="seg"><span>' + icon("joystick", 13) + "Teleoperate<small>move only</small></span><span class='on'>"
             + icon("circle-dot", 13) + "Record<small>save demonstrations</small></span><span>" + icon("circle-play", 13)
             + "Replay<small>repeat an episode</small></span></div>")
    left = panel("What the cameras see", '<div class="cams"><div>' + camera_view("100%", 172) + "<small><b>Front camera</b> · 640 × 480 · 30 fps</small></div><div>"
                 + camera_view("100%", 172, "wrist") + "<small><b>Wrist camera</b> · 640 × 480 · 30 fps</small></div></div>", "video",
                 '<span class="rec">● Recording</span>', "Saved with the joint positions")
    left += panel("Does the follower copy the leader?", '<div class="leg"><span><i class="lb"></i>Follower position</span><span><u class="lm"></u>Leader position</span>'
                  "<span>Right-hand number: the gap between them</span></div>" + joints, "activity", "", "Live joint positions, 0 to 100% of range")
    right = panel("Episode 13 of 50", '<div class="big">00:17<small> of 30 s</small></div><div class="prog"><i style="width:57%"></i></div>'
                  '<div class="kv"><span>Task</span><b>“Pick up the orange cube and put it in the box”</b></div>'
                  '<div class="kv"><span>Saving to</span><b>so100_pick_cube</b></div><div class="btns">' + btn("Finish episode", "check", "pri")
                  + btn("Redo", "refresh-cw") + btn("Stop", "circle-stop", "danger") + "</div>", "circle-dot", "", "One demonstration")
    right += panel("Ready to record", checks, "list-checks", "", "Checked before every session")
    right += panel("The command behind this screen", '<div class="cmd">rp record --robot so100-fc<br>&nbsp;&nbsp;--task "Pick up the orange cube…"<br>&nbsp;&nbsp;--episodes 50</div>',
                   "terminal", btn("Copy", "copy", "sm"))
    return frame("Session", strip, modes + f'<div class="g73"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 3. Data
def data():
    strip = [("Arms", "r", "Not connected"), ("Hugging Face", "g", "Connected"), ("Nebius", "r", "Not running · $0/h")]
    sets = [("so100_pick_cube", "Pick up the orange cube…", "50", "25 min", "410 MB", chip("g", "On the Hub"), True),
            ("so100_stack_cups", "Put the small cup in the big cup", "12", "6 min", "98 MB", chip("y", "Not uploaded"), False),
            ("so100Test", "First test", "3", "2 min", "26 MB", chip("y", "Not uploaded"), False)]
    rows = "".join(f'<div class="dsr{" on" if s[6] else ""}"><div><b>{s[0]}</b><span>{s[1]}</span></div><div>{s[2]}<span>episodes</span></div>'
                   f'<div>{s[3]}<span>of video</span></div><div>{s[4]}<span>on disk</span></div><div>{s[5]}</div></div>' for s in sets)
    eps = "".join(f'<i class="{"bad" if e in (7, 31) else ("on" if e == 12 else "")}">{e + 1}</i>' for e in range(50))
    lead = "M0,70 C40,68 60,20 110,22 S190,78 240,74 S330,30 380,34 S440,52 470,50"
    foll = "M0,72 C44,70 66,25 116,26 S196,76 246,74 S336,35 386,37 S444,53 470,52"
    plot = (f'<svg width="100%" height="104" viewBox="0 0 500 104"><g stroke="#e7e7e7"><path d="M28 12H498M28 50H498"/></g><path d="M28 88H498" stroke="#c2c2c2"/>'
            f'<g font-size="10.5" fill="#666"><text x="-2" y="15">100%</text><text x="4" y="53">50%</text><text x="10" y="91">0%</text><text x="28" y="102">0 s</text>'
            f'<text x="476" y="102">30 s</text></g><g transform="translate(28,4)" fill="none" stroke-width="2"><path d="{lead}" stroke="#257de0"/><path d="{foll}" stroke="#f47230"/></g></svg>')
    left = panel("Your datasets", rows, "database", btn("Upload 2 to the Hub", "upload", "pri"), "One dataset teaches one task")
    left += panel("What to do with this dataset", '<div class="btns wrap">' + btn("Open in the online viewer", "eye") + btn("Replay on the arm", "circle-play")
                  + btn("Replay in Sim", "box") + btn("Train a policy", "graduation-cap", "pri") + "</div>", "arrow-right", "", "so100_pick_cube")
    q = "".join(f'<div class="ck">{chip(k, a)}<span>{b}</span></div>' for k, a, b in
                [("g", "Frame rate", "steady 30 fps in all episodes"), ("g", "Cameras", "front and wrist present everywhere"),
                 ("y", "2 to review", "episodes 8 and 32 are under 5 seconds")])
    right = panel("Episodes in so100_pick_cube", f'<div class="eps">{eps}</div><div class="leg"><span><b class="sw on"></b>Selected</span><span><b class="sw bad"></b>Review this one</span></div>',
                  "layers", "", "Each square is one demonstration")
    right += panel("Episode 13", '<div class="camrow">' + camera_view(172, 112) + f'<div style="flex:1"><div class="leg"><span><i class="lb" style="background:#257de0"></i>Leader</span>'
                   f'<span><i class="lb" style="background:#f47230"></i>Follower</span><span>Elbow position over time</span></div>{plot}</div></div>', "circle-play", "", "Video and joint positions together")
    right += panel("Quality check", q, "list-checks", btn("Delete episode 8", "trash-2", "sm"), "Bad demonstrations teach bad habits")
    return frame("Data", strip, f'<div class="g55"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 4. Train
def train():
    strip = [("Arms", "r", "Not connected"), ("Hugging Face", "g", "Connected"), ("Nebius", "g", "Running · $1.55/h")]
    steps = [("1", "Dataset", "so100_pick_cube", "50 episodes, on the Hub", "g", "Ready"),
             ("2", "Policy", "ACT", "Small, good first choice", "g", "Chosen"),
             ("3", "GPU", "NVIDIA L40S", "48 GB, rented by the second", "g", "Running"),
             ("4", "Safety stops", "Both armed", "Time limit 6 h + stop at end", "g", "Armed")]
    st = "".join(f'<div class="step"><em>{a}</em><div><span>{b}</span><b>{c}</b><small>{d}</small></div>{chip(k, v)}</div>' for a, b, c, d, k, v in steps)
    loss = ('<svg width="100%" height="228" viewBox="0 0 620 168" preserveAspectRatio="xMidYMid meet"><g stroke="#e7e7e7"><path d="M34 12H612M34 58H612M34 104H612"/></g><path d="M34 150H612" stroke="#c2c2c2"/>'
            '<g font-size="10" fill="#666"><text x="10" y="16">6</text><text x="10" y="62">4</text><text x="10" y="108">2</text><text x="10" y="154">0</text>'
            '<text x="34" y="165">0</text><text x="312" y="165">50,000</text><text x="570" y="165">100,000</text></g>'
            '<path d="M34 20 C60 96 90 118 140 126 S250 136 392 141" fill="none" stroke="#257de0" stroke-width="2"/><circle cx="392" cy="141" r="5" fill="#257de0" stroke="#fff" stroke-width="2"/>'
            '<text x="402" y="134" font-size="11" fill="#191919">Now: step 62,000</text></svg>')
    left = panel("Is it learning?", loss, "activity", "", "Prediction error per training step. Lower is better")
    left += panel("What the machine says", '<div class="log"><span>14:02:11</span> VM started, downloading so100_pick_cube from the Hub<br><span>14:05:40</span> Training started, batch size 8<br>'
                  '<span>16:31:07</span> Checkpoint saved at step 60,000 and uploaded to the Hub<br><span>16:35:52</span> Step 62,000 · error 0.39 · 6.9 steps per second</div>', "terminal", btn("Full log", None, "sm"))
    right = panel("Nebius GPU machine", '<div class="big">$4.03<small> spent so far</small></div><div class="kv"><span>Running for</span><b>2 h 36 min</b></div>'
                  '<div class="kv"><span>Time left</span><b>about 1 h 32 min</b></div><div class="kv"><span>Expected total</span><b>about $6.40</b></div>'
                  '<div class="kv"><span>Stops by itself</span><b>when done, or at 20:02</b></div><div class="btns">' + btn("Stop machine now", "circle-stop", "danger") + "</div>",
                  "cloud", chip("g", "Running"), "Uses your credits")
    right += panel("What Nebius can show here", '<div class="ck">' + chip("g", "Running") + "<span>a GPU is on and costs money</span></div>"
                   '<div class="ck">' + chip("r", "Not running") + "<span>no GPU is on, cost is $0/h</span></div>"
                   '<div class="ck">' + chip("y", "Add key file") + "<span>your step: put the Nebius key in place</span></div>", "info")
    right += panel("Saved versions", '<div class="ck">' + chip("g", "Step 60,000") + "<span>on the Hub, ready to try on the arm</span></div>"
                   '<div class="ck">' + chip("g", "Step 40,000") + "<span>on the Hub</span></div>", "save")
    return frame("Train", strip, f'<div class="steps">{st}</div><div class="g73"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 5. Sim
def sim():
    strip = [("Arms", "g", "2 of 2 ready"), ("Hugging Face", "g", "Connected"), ("Nebius", "r", "Not running · $0/h")]
    inner = arm(1, 1, "#ffffff", "#3d4650").split(">", 1)[1].rsplit("</svg>", 1)[0]
    grid = "".join(f'<path d="M{330 + i * 46} 236 L{330 + i * 120} 372" stroke="#c3ccd4"/>' for i in range(-9, 10)) + \
           "".join(f'<path d="M0 {y} H660" stroke="#c3ccd4"/>' for y in (246, 262, 286, 320))
    view = (f'<svg width="100%" height="408" viewBox="0 0 660 352" preserveAspectRatio="xMidYMid slice" style="display:block;border-radius:6px"><defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#e8eef4"/><stop offset="1" stop-color="#f7f9fb"/></linearGradient></defs>'
            f'<rect width="660" height="236" fill="url(#sky)"/><rect y="236" width="660" height="116" fill="#dbe2e8"/>{grid}'
            f'<rect x="452" y="238" width="38" height="34" rx="2" fill="#f47230"/><g transform="translate(150,-20) scale(1.75)">{inner}</g>'
            '<g font-size="12" fill="#333"><text x="452" y="290">cube</text><text x="182" y="288">base</text></g></svg>')
    modes = ('<div class="seg"><span class="on">' + icon("refresh-cw", 13) + "Mirror<small>copy the real arm, live</small></span><span>" + icon("circle-play", 13)
             + "Replay<small>play a recorded episode</small></span><span>" + icon("brain", 13) + "Try a policy<small>no risk to the real arm</small></span></div>")
    cmp_ = "".join(f'<div class="cmp"><b>{n}</b><span>{r}°</span><span>{s}°</span>{chip("g", "Match")}</div>' for n, r, s in
                   [("Base turn", 4, 4), ("Shoulder", -31, -30), ("Elbow", 58, 58), ("Wrist bend", 22, 23), ("Wrist turn", 0, 0), ("Gripper", 12, 12)])
    left = panel("3D view of so100-fc", view, "box", btn("Reset view", "rotate-3d", "sm"), "Physics by MuJoCo, running on this laptop")
    right = panel("Real arm and simulated arm", f'<div class="cmp hd"><b>Joint</b><span>Real</span><span>Sim</span><em></em></div>{cmp_}', "git-compare", "", "Should match")
    right += panel("Scene", '<div class="kv"><span>Robot model</span><b>SO-ARM100</b></div><div class="kv"><span>Objects</span><b>table, 1 cube, 1 box</b></div><div class="btns">'
                   + btn("Edit in URDF Studio", "move-3d") + "</div>", "layers", "", "What is on the table")
    right += panel("Simulator", '<div class="ck">' + chip("g", "Running") + "<span>60 pictures per second, no GPU needed</span></div>", "cpu")
    return frame("Sim", strip, modes + f'<div class="g73"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 6. Doctor log
CHAIN = [("usb", "Cable and USB", "Does Linux see the adapter?", "g", "Passed"), ("cpu", "Driver", "Did Linux load its driver?", "g", "Passed"),
         ("lock", "Permission", "May we open the port?", "g", "Passed"), ("fingerprint", "Identity", "Which arm is this?", "g", "Passed"),
         ("plug", "Port free", "Is another program using it?", "g", "Passed"), ("settings", "Motors and power", "Do all 6 servos answer?", "y", "Your step"),
         ("ruler", "Calibration", "Are joint limits saved?", "n", "Waiting"), ("activity", "Movement", "Does it follow commands?", "n", "Waiting")]


def doctor():
    strip = [("Arms", "y", "1 of 2 ready"), ("Hugging Face", "g", "Connected"), ("Nebius", "y", "Add key file")]
    links = "".join(f'<div class="ln{" on" if k == "y" else ""}"><em>{i}</em>{icon(ic, 16, "#5b6570")}<div><b>{n}</b><span>{q}</span></div>{chip(k, s)}</div>'
                    for i, (ic, n, q, k, s) in enumerate(CHAIN, 1))
    left = panel("Connection chain", links, "route", "", "We stop at the first problem")
    right = panel("Check 6: motors and power", '<div class="exp"><div>' + icon("search", 16, "#257de0") + "<div><b>What we did</b><span>Asked servos 1 to 6 on the follower arm to say hello, at 1,000,000 baud.</span></div></div>"
                  "<div>" + icon("eye", 16, "#257de0") + "<div><b>What we saw</b><span>No servo answered. The adapter itself works.</span></div></div>"
                  "<div>" + icon("lightbulb", 16, "#257de0") + "<div><b>What it usually means</b><span>The arm has no power, or the first motor cable is loose.</span></div></div></div>"
                  '<div class="fix">' + icon("hand", 16) + "<div><b>Your step:</b> 1. Switch on the follower's power supply. 2. Look for the servo light. 3. Press Check again.</div>"
                  + btn("Check again", "refresh-cw", "pri") + "</div>", "settings", chip("y", "Needs your step"), "Follower arm · so100-fc")
    right += panel("Evidence", '<div class="log"><b>$ rp doctor --arm follower --verbose</b><br>adapter&nbsp;&nbsp;&nbsp;1a86:55d3&nbsp; serial 5B14033769&nbsp; driver cdc_acm<br>port&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/dev/ttyACM2&nbsp; group dialout&nbsp; in use by: nobody<br>'
                   "ping&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;expected 1,2,3,4,5,6&nbsp; answered: none<br>voltage&nbsp;&nbsp;&nbsp;no reading</div>", "terminal", btn("Copy report", "clipboard-list", "sm"), "The exact command and its output")
    right += panel("Earlier", '<div class="hist"><span>Today 15:10</span>' + chip("g", "Passed") + '<b>Leader arm, all 8 checks</b></div><div class="hist"><span>Today 14:58</span>' + chip("r", "Failed")
                   + "<b>Follower arm, port in use by LeLab (closed since)</b></div>", "clock", "", "Every check is kept, so you can compare")
    return frame("Doctor log", strip, f'<div class="g46"><div>{left}</div><div>{right}</div></div>')


SCREENS = [
    ("Devices", "What is plugged in, and is it ready?", devices,
     ["Every board starts with <b>what the thing is</b> and what it does; codes such as USB IDs come last, as tags.",
      "Every row has three parts: a plain name, a short explanation, then the value with its status.",
      "A problem shows <b>one step for you</b> in yellow, beside the part that needs it."]),
    ("Session", "Move the arms, record demonstrations, replay them.", session,
     ["Joints use everyday names; the LeRobot motor name sits underneath so you learn both.",
      "The bar is the follower and the marker is the leader. A wide gap turns red: here the gripper is lagging.",
      "The command is always shown, so the screen teaches the terminal."]),
    ("Data", "Look at what you recorded before you spend GPU money on it.", data,
     ["Each dataset says what task it holds, how big it is and whether it is safely on the Hub.",
      "Short or broken episodes are flagged for review.",
      "Uploading is <b>your step</b>, so it is yellow until done."]),
    ("Train", "Rent a GPU, watch it learn, stop paying.", train,
     ["Green means a Nebius machine is on and costing money; the price is in the top bar of every screen.",
      "Training cannot start until both safety stops are armed.",
      "Each saved version goes to the Hub, so nothing is lost when the machine stops."]),
    ("Sim", "A digital twin of so100-fc.", sim,
     ["Mirror mode copies the real arm. Matching angles prove the calibration is right.",
      "Try a new policy here first, before it can hit your table.",
      "Scenes are edited in URDF Studio and run in MuJoCo."]),
    ("Doctor log", "Where exactly does the connection break?", doctor,
     ["Eight checks from the cable to movement, always in the same order.",
      "Each result says what we did, what we saw and what it usually means.",
      "The raw output is always there: this is what LeLab did not show you."]),
]
