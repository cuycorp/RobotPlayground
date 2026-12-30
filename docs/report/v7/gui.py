"""The GUI screens, drawn as real HTML so the layout can be lifted into React later."""
from lib import arm, arm_apart, camera_view, chip, icon, tag

TABS = [("house", "Start"), ("usb", "Devices"), ("pencil-ruler", "Arm specs"), ("play", "Session"), ("database", "Data"),
        ("clipboard-list", "Training plan"), ("graduation-cap", "Train"), ("box", "Sim"), ("stethoscope", "Doctor log")]


def frame(active, strip, body, credits="$50.00 left"):
    strip = strip + [("Credits", "n", credits)]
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
    strip = [("Arms", "y", "1 of 2 ready"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "y", "Add key file")]
    leader = panel(
        "Leader arm", row("cpu", "USB adapter", "Chip that links this arm to the laptop", "WCH CH343", tags=tag("USB ID 1a86:55d3"))
        + row("fingerprint", "Serial number", "Unique to this adapter", "5876042951", chip("g", "Matched"))
        + row("plug", "Current port", "Changes at every replug, so never saved", "/dev/ttyACM1", chip("g", "Free"))
        + row("settings", "Motors", "6 servos, one per joint", "6 of 6 answer", chip("g", "Ready"))
        + row("zap", "Power", "Voltage the servos report", "5.0 V", chip("g", "Normal"))
        + row("ruler", "Calibration", "Do the motors and the file agree?", "so100-fc.json", chip("g", "Matches")),
        "hand", chip("g", "Ready"), "You move this one by hand", "dev")
    follower = panel(
        "Follower arm", row("cpu", "USB adapter", "Chip that links this arm to the laptop", "WCH CH343", tags=tag("USB ID 1a86:55d3"))
        + row("fingerprint", "Serial number", "Unique to this adapter", "5B14033769", chip("g", "Matched"))
        + row("plug", "Current port", "Changes at every replug, so never saved", "/dev/ttyACM2", chip("g", "Free"))
        + row("settings", "Motors", "6 servos, one per joint", "0 of 6 answer", chip("y", "No power"))
        + row("zap", "Power", "Voltage the servos report", "No reading", chip("y", "Switch on"))
        + '<div class="fix">' + icon("hand", 16) + "<div><b>Your step: switch on the follower's power supply.</b> USB works, but no servo "
          "answers. USB powers only the adapter; the servos need their own supply.</div>" + btn("Check again", "refresh-cw", "pri") + "</div>",
        "bot", chip("y", "Needs your step"), "Copies the leader, or runs a policy", "dev")
    cam = panel(
        "Cameras", '<div class="camrow">' + camera_view(134, 100) + '<div style="flex:1">'
        + row("smartphone", "Exterior camera", "Sees the whole table", "Your phone", chip("g", "Live"), tag("DroidCam, USB cable"))
        + row("monitor", "Picture", "Size and speed", "640 × 480 · 30 fps", chip("g", "Steady")) + "</div></div>"
        + '<div class="slot">' + icon("camera", 18, "#77828b") + "<div><b>Wrist camera</b><span>Optional. Its place is kept free.</span></div>"
        + btn("Add camera", None, "sm") + chip("n", "Not installed") + "</div>",
        "camera", chip("g", "1 of 1 ready"), "What the policy will see", "dev")
    other = panel(
        "Other things plugged in",
        '<div class="item">' + icon("smartphone", 18, "#5b6570") + "<div><b>Your phone, as a serial port</b><span>Phones also appear as /dev/ttyACM0. We use its camera and ignore this part.</span></div>"
        + chip("n", "Ignored") + "</div>"
        '<div class="item">' + icon("camera", 18, "#5b6570") + "<div><b>Laptop webcam</b><span>It moves with the screen, so it is a spare only.</span></div>" + btn("Use this instead", None, "sm") + chip("n", "Spare") + "</div>"
        '<div class="item">' + icon("circle-help", 18, "#9a6a00") + "<div><b>New USB device</b><span>We have not seen this one before. What is it?</span></div>"
        + btn("Choose", None, "sm") + chip("y", "Pick a role") + "</div>", "scan-search", "", "Found on USB, not part of so100-fc", "dev")
    return frame("Devices", strip, f'<div class="g2">{leader}{follower}{cam}{other}</div>'
                 f'<div class="bar">{btn("Start teleoperation", "joystick", "dis")}<span>Available when both arms are green.</span>'
                 f'<span class="sp"></span>{btn("Run all checks", "stethoscope")}{btn("Save as so100-fc", "save")}</div>')


# ------------------------------------------------------------------ Arm specs
# name, motor name, range in the model, range of the leader, range of the follower (degrees; calibration of 22 December 2026)
LIMITS = [("Base turn", "shoulder_pan", 220, 182, 258), ("Shoulder", "shoulder_lift", 200, 243, 209), ("Elbow", "elbow_flex", 190, 194, 200),
          ("Wrist bend", "wrist_flex", 190, 219, 225), ("Wrist turn", "wrist_roll", 320, None, None), ("Gripper", "gripper", 110, 101, 136)]


def specs():
    strip = [("Arms", "g", "2 of 2 ready"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "r", "Not running · $0/h")]
    kv = lambda rows: "".join(f'<div class="kv"><span>{a}</span><b>{b}</b></div>' for a, b in rows)
    slider = ('<div style="display:flex;gap:10px;align-items:center;margin-top:8px"><b>Together</b><div style="flex:1;height:5px;background:var(--blue);border-radius:3px;position:relative">'
              '<i style="position:absolute;right:0;top:-6px;width:17px;height:17px;border-radius:50%;background:#fff;border:3px solid var(--blue)"></i></div><b>Apart</b></div>')
    left = panel("SO-100, 3D view", arm_apart("height:392px;width:100%;background:#eef1f6") + slider, "box", btn("Reset view", "rotate-3d", "sm"), "Drag to turn it. Click a part to select it")
    row_ = lambda i, n, m, model, f: (f'<div class="lim{" on" if i == 3 else ""}"><div class="jn"><b>{i}. {n}</b><span>{m}</span></div><div class="lb2">'
        + (f'<i class="f" style="width:{f / 3.6:.0f}%"></i>' if f else "") + f'<i class="m" style="width:{model / 3.6:.0f}%"></i></div><div class="v">{f"{f}°" if f else "–"}</div>'
        + (chip("g", "Measured") if f else chip("n", "Not measured")) + "</div>")
    right = panel("How far each joint can turn", '<div class="leg"><span><i class="lb"></i>This arm, measured</span><span><i class="lb" style="background:#b3bdc6"></i>3D model, approximate</span><span>Full width: 360°</span></div>'
                  + "".join(row_(i, n, m, mo, f) for i, (n, m, mo, _, f) in enumerate(LIMITS, 1)), "ruler", btn("Leader", None, "sm") + btn("Follower", "check", "sm"), "From its calibration")
    right += panel("Selected: motor 3, elbow", '<div class="g2" style="gap:0 18px"><div>' + kv([("Motor", "Feetech STS3215"), ("Supply", "5 V"), ("Force, at 6 V", "16.5 kg·cm at most")]) + "</div><div>"
                   + kv([("Sensor", "magnetic, inside the motor"), ("Smallest step", "0.09°"), ("Also reports", "speed, load, heat, volts")]) + "</div></div>", "settings", "", "Bends the forearm")
    return frame("Arm specs", strip, f'<div class="g55"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 2. Session
JOINTS = [("Base turn", "shoulder_pan", 52, 53), ("Shoulder", "shoulder_lift", 38, 37), ("Elbow", "elbow_flex", 71, 70),
          ("Wrist bend", "wrist_flex", 45, 44), ("Wrist turn", "wrist_roll", 50, 50), ("Gripper", "gripper", 22, 30)]


def session():
    strip = [("Arms", "g", "2 of 2 ready"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "r", "Not running · $0/h")]
    joints = "".join(
        f'<div class="jr"><div class="jn"><b>{n}</b><span>motor {i} · {m}</span></div><div class="jb"><i style="width:{f}%"></i>'
        f'<u style="left:{l}%"></u></div><div class="jv">{abs(l - f)}%</div><div>{chip("g", "Follows") if abs(l - f) < 5 else chip("r", "Lagging")}</div></div>'
        for i, (n, m, l, f) in enumerate(JOINTS, 1))
    checks = "".join(f'<div class="ck">{chip("g", a)}<span>{b}</span></div>' for a, b in
                     [("Leader arm", "connected and calibrated"), ("Follower arm", "connected and calibrated"),
                      ("Exterior camera", "phone, 30 frames per second"), ("Disk", "300 GB free")])
    modes = ('<div class="seg"><span>' + icon("joystick", 13) + "Teleoperate<small>move only</small></span><span class='on'>"
             + icon("circle-dot", 13) + "Record<small>save demonstrations</small></span><span>" + icon("circle-play", 13)
             + "Replay<small>repeat an episode</small></span></div>")
    left = panel("What the cameras see", '<div class="cams"><div>' + camera_view("100%", 172) + "<small><b>Exterior camera</b> · your phone · 640 × 480 · 30 fps</small></div><div>"
                 + '<div class="empty">' + icon("camera", 26, "#8a949d") + "<b>Wrist camera</b><span>Not installed. Its picture will appear here.</span></div><small><b>Wrist camera</b> · optional, empty for now</small></div></div>", "video",
                 '<span class="rec">● Recording</span>', "Saved with the joint positions")
    left += panel("Does the follower copy the leader?", '<div class="leg"><span><i class="lb"></i>Follower position</span><span><u class="lm"></u>Leader position</span>'
                  "<span>Right-hand number: the gap between them</span></div>" + joints, "activity", "", "Live joint positions, 0 to 100% of range")
    right = panel("Episode 13 of 50", '<div class="big">00:17<small> of 30 s</small></div><div class="prog"><i style="width:57%"></i></div>'
                  '<div class="kv"><span>Task</span><b>“Put the cube in the box”</b></div>'
                  '<div class="kv"><span>Saving to</span><b>so100_cube_in_box</b></div><div class="btns">' + btn("Finish episode", "check", "pri")
                  + btn("Redo", "refresh-cw") + btn("Stop", "circle-stop", "danger") + "</div>", "circle-dot", "", "One demonstration")
    right += panel("Ready to record", checks, "list-checks", "", "Checked before every session")
    right += panel("The command behind this screen", '<div class="cmd">rp record --robot so100-fc<br>&nbsp;&nbsp;--task "Put the cube in the box"<br>&nbsp;&nbsp;--episodes 50</div>',
                   "terminal", btn("Copy", "copy", "sm"))
    return frame("Session", strip, modes + f'<div class="g73"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 3. Data
def data():
    strip = [("Arms", "r", "Not connected"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "r", "Not running · $0/h")]
    sets = [("so100_cube_in_box", "Put the cube in the box", "50", "25 min", "250 MB", chip("g", "On the Hub, public"), True),
            ("so100_stack_cups", "Put the small cup in the big cup", "12", "6 min", "60 MB", chip("y", "Not uploaded"), False),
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
                  + btn("Replay in Sim", "box") + btn("Train a policy", "graduation-cap", "pri") + "</div>", "arrow-right", "", "so100_cube_in_box")
    q = "".join(f'<div class="ck">{chip(k, a)}<span>{b}</span></div>' for k, a, b in
                [("g", "Frame rate", "steady 30 fps in all episodes"), ("g", "Cameras", "exterior camera present in every episode"),
                 ("y", "2 to review", "episodes 8 and 32 are under 5 seconds")])
    right = panel("Episodes in so100_cube_in_box", f'<div class="eps">{eps}</div><div class="leg"><span><b class="sw on"></b>Selected</span><span><b class="sw bad"></b>Review this one</span></div>',
                  "layers", "", "Each square is one demonstration")
    right += panel("Episode 13", '<div class="camrow">' + camera_view(172, 112) + f'<div style="flex:1"><div class="leg"><span><i class="lb" style="background:#257de0"></i>Leader</span>'
                   f'<span><i class="lb" style="background:#f47230"></i>Follower</span><span>Elbow position over time</span></div>{plot}</div></div>', "circle-play", "", "Video and joint positions together")
    right += panel("Quality check", q, "list-checks", btn("Delete episode 8", "trash-2", "sm"), "Bad demonstrations teach bad habits")
    return frame("Data", strip, f'<div class="g55"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 5. Training plan
def plan():
    strip = [("Arms", "r", "Not connected"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "r", "Not running · $0/h")]
    kv = lambda rows: "".join(f'<div class="kv"><span>{a}</span><b>{b}</b></div>' for a, b in rows)
    cost = lambda rows: "".join(f'<div class="cost"><div><b>{a}</b><span>{b}</span></div><b>{c}</b></div>' for a, b, c in rows)
    ask = ('<div class="fix" style="margin:0 0 10px">' + icon("hand", 16) + "<div><b>Your step: read this plan, then decide.</b> Nothing is rented and nothing is paid until you press Start training.</div>"
           + btn("Not now") + btn("Start training", "play", "pri") + "</div>")
    left = panel("What will be trained", kv([("Dataset", "so100_cube_in_box, 50 episodes"), ("Policy", "ACT"), ("Training steps", "100,000"), ("Saved versions", "one every 10,000 steps, on Hugging Face"),
                 ("Result", "cuycorp/act_so100_cube_in_box")]), "graduation-cap", btn("Change", None, "sm"), "One training run")
    left += panel("How long it will take", cost([("Machine starts", "Installs LeRobot", "5 min"), ("Training", "100,000 steps at 6.9 steps per second, from your speed test", "4 h 02 min"),
                  ("Machine is deleted", "After 10 minutes without work", "10 min")]) + '<div class="cost tot"><div><b>Total</b><span>You pay for all three parts</span></div><b>4 h 17 min</b></div>', "clock")
    right = panel("What it will cost", '<div class="big">$7.96<small> expected, tax included</small></div>' + kv([("GPU time", "4 h 17 min × $1.55 = $6.63"), ("Tax, 20% in this example", "$1.33"), ("Your credits now", "$50.00"), ("Your credits afterwards", "about $42.04")]),
                  "dollar-sign", chip("g", "Credits are enough"))
    right += panel("Which GPU", kv([("GPU", "1 × L40S, 48 GB"), ("Provider", "Nebius"), ("Price", "$1.55 per hour before tax"), ("The same GPU elsewhere", "RunPod, $1.09 per hour, not your credits")]), "cloud", btn("Change", None, "sm"))
    checks = panel("How we check it while it runs", '<div class="cks">' + "".join(f'<div class="ck">{chip("n", a)}<span>{b}</span></div>' for a, b in
                   [("Every 5 minutes", "is the step count still going up?"), ("Every 10,000 steps", "save a version, show its error and speed; you continue or stop"),
                    ("No new step for 15 min", "stop, and delete the machine")]) + "</div>", "stethoscope")
    return frame("Training plan", strip, '<div class="plan">' + ask + f'<div class="g55"><div>{left}</div><div>{right}</div></div><div style="margin-top:10px">{checks}</div></div>')


# ------------------------------------------------------------------ 6. Train
def train():
    strip = [("Arms", "r", "Not connected"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "g", "Running · $1.55/h")]
    steps = [("1", "Dataset", "so100_cube_in_box", "50 episodes, on the Hub", "g", "Ready"),
             ("2", "Policy", "ACT", "Small, good first choice", "g", "Chosen"),
             ("3", "GPU and provider", "L40S from Nebius", "As approved in the plan", "g", "Running"),
             ("4", "Checks", "Every 5 minutes", "Stops if progress stops", "g", "On")]
    st = "".join(f'<div class="step"><em>{a}</em><div><span>{b}</span><b>{c}</b><small>{d}</small></div>{chip(k, v)}</div>' for a, b, c, d, k, v in steps)
    loss = ('<svg width="100%" height="228" viewBox="0 0 620 168" preserveAspectRatio="xMidYMid meet"><g stroke="#e7e7e7"><path d="M34 12H612M34 58H612M34 104H612"/></g><path d="M34 150H612" stroke="#c2c2c2"/>'
            '<g font-size="10" fill="#666"><text x="10" y="16">6</text><text x="10" y="62">4</text><text x="10" y="108">2</text><text x="10" y="154">0</text>'
            '<text x="34" y="165">0</text><text x="312" y="165">50,000</text><text x="570" y="165">100,000</text></g>'
            '<path d="M34 20 C60 96 90 118 140 126 S250 136 392 141" fill="none" stroke="#257de0" stroke-width="2"/><circle cx="392" cy="141" r="5" fill="#257de0" stroke="#fff" stroke-width="2"/>'
            '<text x="402" y="134" font-size="11" fill="#191919">Now: step 62,000</text></svg>')
    left = panel("Is it learning?", loss, "activity", "", "Prediction error per training step. Lower is better")
    left += panel("What the machine says", '<div class="log"><span>14:02:11</span> VM started, downloading so100_cube_in_box from the Hub<br><span>14:05:40</span> Training started, batch size 8<br>'
                  '<span>16:31:07</span> Checkpoint saved at step 60,000 and uploaded to the Hub<br><span>16:35:52</span> Step 62,000 · error 0.39 · 6.9 steps per second</div>', "terminal", btn("Open in Trackio", None, "sm"))
    right = panel("GPU machine", '<div class="big">$4.83<small> spent so far, tax included</small></div><div class="kv"><span>Running for</span><b>2 h 36 min</b></div>'
                  '<div class="kv"><span>Time left</span><b>about 1 h 41 min</b></div><div class="kv"><span>Expected total</span><b>about $7.96</b></div><div class="kv"><span>Credits left after this run</span><b>about $42.04</b></div>'
                  '<div class="kv"><span>Stops by itself</span><b>when done, about 18:19</b></div><div class="btns">' + btn("Stop machine now", "circle-stop", "danger") + "</div>",
                  "cloud", chip("g", "Running"), "Rented from Nebius")
    right += panel("Is it healthy?", "".join(f'<div class="ck">{chip("g", a)}<span>{b}</span></div>' for a, b in
                   [("Moving forward", "new steps 1 minute ago"), ("Learning", "error 0.41 at step 50,000, now 0.39"), ("On plan", "6.9 steps per second, as expected")]), "stethoscope", "", "Checked every 5 minutes")
    right += panel("Saved versions", '<div class="ck">' + chip("g", "Step 60,000") + "<span>on the Hub, ready to try on the arm</span></div>", "save")
    return frame("Train", strip, f'<div class="steps">{st}</div><div class="g73"><div>{left}</div><div>{right}</div></div>', "$45.17 left")


# ------------------------------------------------------------------ 5. Sim
def sim():
    strip = [("Arms", "g", "2 of 2 ready"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "r", "Not running · $0/h")]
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
    left = panel("3D view of so100-fc", view, "box", btn("Reset view", "rotate-3d", "sm"), "Physics by MuJoCo, running inside this browser")
    right = panel("Real arm and simulated arm", f'<div class="cmp hd"><b>Joint</b><span>Real</span><span>Sim</span><em></em></div>{cmp_}', "git-compare", "", "Should match")
    right += panel("Scene", '<div class="kv"><span>Robot model</span><b>SO-ARM100</b></div><div class="kv"><span>Objects</span><b>table, 1 cube, 1 box</b></div><div class="btns">'
                   + btn("Put the cube back", "refresh-cw") + "</div>", "layers", "", "What is on the table")
    right += panel("Simulator", '<div class="ck">' + chip("g", "Running") + "<span>60 pictures per second, no server needed</span></div>", "cpu")
    return frame("Sim", strip, modes + f'<div class="g73"><div>{left}</div><div>{right}</div></div>')


# ------------------------------------------------------------------ 6. Doctor log
CHAIN = [("usb", "Cable and USB", "Does Linux see the adapter?", "g", "Passed"), ("cpu", "Driver", "Did Linux load its driver?", "g", "Passed"),
         ("lock", "Permission", "May we open the port?", "g", "Passed"), ("fingerprint", "Identity", "Which arm is this?", "g", "Passed"),
         ("plug", "Port free", "Is another program using it?", "g", "Passed"), ("settings", "Motors and power", "Do all 6 servos answer?", "y", "Your step"),
         ("ruler", "Calibration", "Is it the right one for this arm?", "n", "Waiting"), ("activity", "Movement", "Does it follow commands?", "n", "Waiting")]


def doctor():
    strip = [("Arms", "y", "1 of 2 ready"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "y", "Add key file")]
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


# ------------------------------------------------------------------ 0. Start
def start():
    strip = [("Arms", "g", "2 of 2 ready"), ("Hugging Face", "g", "Connected"), ("GPU · Nebius", "r", "Not running · $0/h")]
    steps = [("1", "Record", "50 demonstrations", "Session screen", "g", "Done"), ("2", "Share", "Public dataset", "Data screen", "g", "Done"),
             ("3", "Train", "ACT policy", "Training plan screen", "y", "Your step"), ("4", "Run", "10 tries on the arm", "Session screen", "n", "Waiting")]
    st = "".join(f'<div class="step"><em>{a}</em><div><b>{b}</b><small>{c}</small><span>{d}</span></div>{chip(k, v)}</div>' for a, b, c, d, k, v in steps)
    credits = panel("Your credits", '<div class="big">$50.00<small> left, estimated</small></div><div class="stack"><i style="width:40%"></i><i class="a" style="width:38%"></i><i class="b" style="width:22%"></i></div>'
                    '<div class="leg"><span><b class="sw s1"></b>Stays free: $20</span><span><b class="sw s2"></b>May be needed: $19</span><span><b class="sw s3"></b>Surely needed: $11</span></div>'
                    '<div class="kv"><span>You typed this balance on</span><b>19 December</b></div><div class="kv"><span>Spent since then</span><b>$0.00</b></div>'
                    '<div class="btns">' + btn("Update balance", "coins") + btn("Open Nebius billing", "globe") + "</div>", "coins", "", "Nebius")
    rows = [("Speed test", "15 minutes, gives a precise estimate", "$0.39"), ("Training", "3 runs of 2 to 6 hours", "$9.29 to $27.87"),
            ("Remote policy", "1 hour, only if the laptop is too slow", "$1.55")]
    est = panel("What this task will cost", "".join(f'<div class="cost"><div><b>{a}</b><span>{b}</span></div><b>{c}</b></div>' for a, b, c in rows)
                + '<div class="cost tot"><div><b>Expected total</b><span>L40S at $1.55 per hour, before tax</span></div><b>$11 to $30</b></div>', "dollar-sign", chip("g", "Credits are enough"), "Put the cube in the box")
    nxt = panel("Your next step", '<div class="fix" style="margin-top:0">' + icon("hand", 16) + "<div><b>Read the plan for the speed test.</b> It would rent an L40S for about 15 minutes and cost about $0.39 before tax.</div>"
                + btn("Open training plan", "clipboard-list", "pri") + "</div>", "flag")
    ready = panel("Ready today", "".join(f'<div class="ck">{chip(k, a)}<span>{b}</span></div>' for k, a, b in
                  [("g", "Arms", "leader and follower answer"), ("g", "Exterior camera", "your phone, 30 frames per second"), ("n", "Wrist camera", "not installed, optional"), ("g", "Keys", "Hugging Face and Nebius in place")]), "list-checks")
    return frame("Start", strip, f'<div class="task">{icon("target", 18, "#257de0")}<b>Task: put the cube in the box</b></div><div class="steps">{st}</div><div class="g2">{credits}{est}</div>'
                 f'<div class="g2" style="margin-top:10px">{nxt}{ready}</div>')


# ------------------------------------------------------------------ 8. Live site
def live():
    tabs = "".join(f'<div class="tab{" on" if t == "Start" else ""}">{icon(i, 14)}{t}</div>' for i, t in TABS)
    inner = arm(1, 1, "#ffffff", "#3d4650").split(">", 1)[1].rsplit("</svg>", 1)[0]
    view = (f'<svg width="100%" height="238" viewBox="0 0 520 238" preserveAspectRatio="xMidYMid slice" style="display:block;border-radius:6px"><rect width="520" height="170" fill="#eaf0f5"/><rect y="170" width="520" height="68" fill="#dbe2e8"/>'
            f'<rect x="330" y="172" width="28" height="26" rx="2" fill="#f47230"/><path d="M392 168h54v32h-54z" fill="none" stroke="#257de0" stroke-width="3"/><g transform="translate(90,0) scale(1.18)">{inner}</g></svg>')
    left = panel("Try the robot", view + '<div class="btns">' + btn("Put the cube in the box", "play", "pri") + btn("Move the joints", "sliders-horizontal") + btn("Reset", "refresh-cw") + "</div>", "box", chip("g", "Running"), "A 3D so100-fc inside your browser")
    right = panel("Watch a demonstration", '<div class="camrow">' + camera_view(210, 138) + '<div style="flex:1"><div class="kv"><span>Dataset</span><b>so100_cube_in_box</b></div><div class="kv"><span>Episode</span><b>13 of 50</b></div>'
                  '<div class="kv"><span>Loaded from</span><b>Hugging Face</b></div><div class="btns">' + btn("Next episode", "chevron-right") + "</div></div></div>", "video", "", "Real recordings, public")
    right += panel("Does it work?", '<div class="big">6 of 10<small> tries ended with the cube in the box</small></div><div class="kv"><span>Policy</span><b>ACT, trained on 50 demonstrations</b></div><div class="kv"><span>Training cost</span><b>$7.96</b></div>', "target", btn("Training charts", None, "sm"), "Last result")
    bar = '<div class="demo">' + icon("info", 16) + "<div><b>This is the public demo.</b> It shows recordings and a simulator. The real arms can only be moved from the owner's laptop.</div>" + btn("View the code", "globe", "sm") + "</div>"
    return f"""<div class="app"><div class="url"><i></i><i></i><i></i><span>{icon("lock", 11)}cuycorp.github.io/RobotPlayground</span></div>
      <div class="top"><div class="logo">{icon("bot", 18, "#257de0")}<b>RobotPlayground</b></div><div class="robot"><span>Robot</span><b>so100-fc</b></div><div class="strip"><div class="sys"><span>Mode</span>{chip("n", "Public demo")}</div></div></div>
      <div class="tabs">{tabs}</div><div class="screen">{bar}<div class="g55"><div>{left}</div><div>{right}</div></div></div></div>"""


SCREENS = [
    ("Start", "What does this task need, and can I afford it?", start,
     ["Your credits and the expected cost are the <b>first thing you see</b>, before anything is rented.",
      "The four steps show how far the task has come. Yellow marks the one waiting for you.",
      "The speed test replaces the first guess with a measured estimate."]),
    ("Devices", "What is plugged in, and is it ready?", devices,
     ["Every board starts with <b>what the thing is</b> and what it does; codes such as USB IDs come last, as tags.",
      "Every row has three parts: a plain name, a short explanation, then the value with its status.",
      "The <b>wrist camera has its place already</b>. Adding one later fills the empty slot; nothing else moves."]),
    ("Arm specs", "What is my arm made of, and how far can it move?", specs,
     ["<b>New in version 7.</b> The slider pulls the parts apart. A click on a motor also selects its joint in the list, and the other way round.",
      "Blue is what your arm reached during calibration. Grey is the 3D model, which is only approximate.",
      "The screen reads files and never opens a port, so it also works with the arms unplugged."]),
    ("Session", "Move the arms, record demonstrations, replay them.", session,
     ["Joints use everyday names; the LeRobot motor name sits underneath so you learn both.",
      "The bar is the follower and the marker is the leader. A wide gap turns red: here the gripper is lagging.",
      "The command is always shown, so the screen teaches the terminal."]),
    ("Data", "Look at what you recorded before you spend GPU money on it.", data,
     ["Each dataset says what task it holds, how big it is and whether it is safely on the Hub.",
      "Short or broken episodes are flagged for review.",
      "The dataset is public. Uploading is <b>your step</b>, so it is yellow until done."]),
    ("Training plan", "What will this training do, and what will it cost? You decide before anything is rented.", plan,
     ["<b>New in version 4.</b> It appears before every paid run, also before the short speed test.",
      "There is no spending limit. You see the time, the cost and your credits, and you decide.",
      "Approving the plan starts the run and opens the Train screen."]),
    ("Train", "Watch it learn, and see that it is still healthy.", train,
     ["Green means a GPU is on and costing money. Price and credits stay in the top bar of every screen.",
      "The training is <b>checked every 5 minutes</b>. If it stops moving forward, it is stopped and the machine is deleted.",
      "Each saved version goes to the Hub, so nothing is lost when the machine stops."]),
    ("Sim", "A digital twin of so100-fc.", sim,
     ["Mirror mode copies the real arm. Matching angles are a good sign that the calibration is right.",
      "Try a new policy here first, before it can hit your table.",
      "It runs in the browser, so the same screen also works on the live site."]),
    ("Doctor log", "Where exactly does the connection break?", doctor,
     ["Eight checks from the cable to movement, always in the same order.",
      "Each result says what we did, what we saw and what it usually means.",
      "The raw output is always there: this is what LeLab did not show you."]),
    ("Live site", "The same app on GitHub Pages, for anyone to visit.", live,
     ["Visitors can play with the simulated arm and watch your real, public demonstrations.",
      "No keys, no controls for the real arms and no GPU buttons exist on this version.",
      "It is built from the same code, so improving the app improves the site."]),
]
