"""Build docs/RobotPlayground_Project_Definition_v2.pdf (HTML -> PDF with headless Chrome).

    python3 docs/report/v2/build.py        # needs google-chrome and pdftotext, no Python packages
"""
import os
import re
import subprocess

from gui import SCREENS
from lib import HERE, callout, chip, code, find_chrome, icon, pre, scored, table, tag

OUT = os.path.normpath(os.path.join(HERE, "..", "..", "RobotPlayground_Project_Definition_v2.pdf"))
DATE = "19 December 2026"
ARROW = ('<svg class="arw" viewBox="0 0 100 9" preserveAspectRatio="none"><path d="M0 4.5H96" stroke="#257de0" stroke-width="1.6" vector-effect="non-scaling-stroke"/>'
         '<path d="{}" fill="none" stroke="#257de0" stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>')
RIGHT, LEFT = ARROW.format("M90 1L97 4.5L90 8"), ARROW.format("M10 1L3 4.5L10 8")

TOC = []


def sec(title, part, kind=""):
    """Open a section; numbered and listed in the contents."""
    n = len(TOC) + 1
    TOC.append((n, title, part))
    return f'<section class="{kind}" id="s{n}"><h1><span class="num">{n}</span>{title}</h1>'


# ================================================================== PART A
def lelab():
    return sec("Are we going to use LeLab?", "A") + f"""
    <p class="lead"><b>No. LeLab is not part of RobotPlayground at any point.</b> We use LeRobot directly, which is the library LeLab itself is built on.
    You can leave LeLab installed: it does no harm if it is closed while we work, because only one program can use an arm at a time.</p>
    {table(["Question", "Answer"], [
        ["Do we run it?", "No. No slice of the plan depends on it."],
        ["Do we copy its code?", "No. We take ideas: guided calibration, a recording screen, and a list of training jobs."],
        ["Do we lose anything?", "No. Your calibration files and datasets belong to LeRobot, not to LeLab. Both calibration files already load in our setup (tested)."],
        ["Why not repair it?", "Its weak point is the design: it saves port names that change, and shows little about what failed. Repairing that means maintaining a copy of a fast-moving project."],
        ["When could it be useful?", "As a second opinion. If our tool and LeLab both fail at the same step, the cause is the hardware."]], [26, 74])}
    <h2>Two corrections to version 1</h2>
    <p>For this version I read the LeLab code installed on your laptop instead of only its documentation. Two things I wrote in version 1 were wrong:</p>
    <ul><li><b>“LeLab only works with the SO-101” was not the cause.</b> In LeRobot, SO-100 and SO-101 are the same driver under two names, and they share the same calibration folder.</li>
    <li><b>“LeLab is not installed” was wrong.</b> It is installed as a separate tool, with its own LeRobot 0.7.0.</li></ul>
    <p>The real causes are in section 3.</p></section>"""


def machine():
    bars = [("Vision model, 1 camera", 348, 0), ("Vision model, 2 cameras", 800, 0), ("Decision model", 383, 0), ("Whole ACT policy", 1180, 1)]
    hb = "".join(f'<div>{n}{" <small>(estimate)</small>" if e else ""}</div><div class="tr"><i class="{"est" if e else ""}" style="width:{v / 1450 * 100:.1f}%"></i>'
                 f'<b style="left:calc({v / 1450 * 100:.1f}% + 6px)">{v:,} ms</b></div>' for n, v, e in bars)
    ok, no, mid = (lambda t="Yes": chip("g", t)), (lambda t="No": chip("r", t) if t != "No" else "<small>No</small>"), (lambda t: chip("n", t))
    return sec("What your laptop can and cannot do", "A") + f"""
    <p class="lead">The laptop is a good <b>robot controller</b> and a poor <b>AI trainer</b>. It has no graphics card usable for AI, so every training job goes to Nebius.</p>
    {table(["Part", "What you have", "What it means for this project"], [
        ["Processor", "Intel i7-8565U, 4 cores / 8 threads", "Good for moving the arms, recording and simulation. Slow for AI models."],
        ["Memory", "14 GB", "Enough. Close heavy browser tabs when recording and simulating together."],
        ["Free disk", "About 300 GB", "Room for thousands of short demonstrations."],
        ["USB", "All devices share one USB 2.0 connection", "Use the compressed MJPG camera format, and plug a second camera into a USB 3 port."],
        ["Software", "Ubuntu 25.10, Docker 29.4", "Docker is ready. We tested it with your camera and calibration files."]], [14, 34, 52])}
    <h2>How long one AI decision takes on this laptop</h2>
    <div class="hb">{hb}</div>
    <p class="cap">Measured on this processor, except the hatched bar, which adds the parts together. ACT plans 100 moves at once, which lasts 3.3 seconds at 30 moves per second.
    So about 1.2 seconds per decision can work for a first try. Training cannot: one step takes 6.4 s, so a 100,000-step run would take about 7 days.</p>
    <h2>Where each job runs</h2>
    {table(["Job", "Laptop", "Nebius", "Hugging Face"], [
        ["Move the arms, calibrate, record", ok("Yes, always here"), no(), no()],
        ["Store and share datasets and policies", mid("Local copy"), mid("Temporary"), ok("Main home")],
        ["Train a policy", no("Too slow"), ok(), mid("Possible, costs extra")],
        ["Run a small policy (ACT) on the arm", ok("Try first"), ok("If too slow"), no()],
        ["Run a large policy (SmolVLA, pi0)", no("Too slow"), ok(), no()],
        ["Simulate one arm in MuJoCo", ok(), mid("Not needed"), no()]], [37, 21, 20, 22])}
    {callout("The rule", "Anything on a USB cable stays on the laptop. Anything needing a GPU goes to Nebius. Anything worth keeping goes to Hugging Face.", "n", "lightbulb")}</section>"""


def diagnosis():
    steps = [("usb", "Cable and USB", "g", "Worked", "Linux saw both arm adapters in November."), ("cpu", "Driver", "g", "Worked", "Linux loaded the right driver for both."),
             ("lock", "Permission", "g", "Worked", "Your user may open serial ports."), ("tag", "Which port?", "r", "Broke here", "LeLab looked for a port name that no longer existed."),
             ("settings", "Motors", "n", "Never reached", "Not tested yet: the arms are unplugged today.")]
    ch = "".join(f'<div class="{k}">{icon(i, 18)}<b>{n}</b>{d}<br>{chip(k, s)}</div>' for i, n, k, s, d in steps)
    return sec("Diagnosis: why the arms were not detected", "A") + f"""
    <p class="lead">The arms were connected. Most likely, LeLab was looking for them <b>under an old name</b>. Linux gives each arm a name such as {code("/dev/ttyACM0")} in the order
    you plug things in, so the name changes. LeLab saved that name as if it were permanent.</p>
    <div class="chain">{ch}</div>
    <h2>What we found</h2>
    {table(["Finding", "Evidence on your laptop", "Effect"], [
        ["<b>1. Old port name saved</b><br>" + chip("r", "Most likely cause"), "LeLab's file says the follower is on " + code("/dev/ttyACM4") + ", last written on 7 June 2026. In November Linux listed the arms as ttyACM0 and ttyACM1.", "LeLab opens a port that does not exist."],
        ["<b>2. Names are reused</b><br>" + chip("r", "Contributes"), "Earlier today your Android phone was " + code("/dev/ttyACM0") + ", a name an arm had in November.", "A saved name can point to the wrong device."],
        ["<b>3. Robot saved half empty</b><br>" + chip("r", "Contributes"), "The robot saved in LeLab has no follower port, no calibration and no camera.", "It could not start even with the right port."],
        ["<b>4. No useful list of devices</b><br>" + chip("r", "Contributes"), "LeLab's code lists every terminal on the system (about 100 here) without saying which is an arm.", "You cannot see what is wrong."],
        ["<b>5. Two LeRobot versions</b><br>" + chip("n", "Risk"), "Your own copy is 0.5.2, a development version that was never released. LeLab brings 0.7.0.", "Commands and results can differ."]], [25, 47, 28])}
    <h2>What is not the cause</h2>
    <p>The USB driver, your permissions, and the SO-100 / SO-101 naming are all fine.</p>
    <h2>What we do not know yet</h2>
    <ul><li>Which adapter belongs to the leader and which to the follower. Their serial numbers are {code("5B14033769")} and {code("5876042951")}.</li>
    <li>Whether all 12 motors answer today, because the arms were not plugged in for this check.</li></ul>
    {callout("What this means for the design", "Each adapter has a <b>serial number that never changes</b>. RobotPlayground recognises an arm by that number and looks up the current port every time. The steps to do this are in Part B.", "n", "fingerprint")}</section>"""


def definition():
    return sec("What we are building", "A") + f"""
    <p class="lead">RobotPlayground is a small app that <b>remembers your robot</b>, <b>shows exactly where a connection breaks</b>, and takes you from a demonstration to a trained
    policy without retyping settings. Your robot is called <b>so100-fc</b> everywhere: in the app, the files and the commands.</p>
    {table(["", "Goal", "We are done when"], [
        [icon("refresh-cw", 17, "#257de0"), "<b>Reconnect</b>", "You unplug and replug the arms in any order, and teleoperation starts in under 30 seconds with nothing to type in."],
        [icon("stethoscope", 17, "#257de0"), "<b>Explain</b>", "When something fails, the app names the failing step, shows the evidence and tells you what to do."],
        [icon("circle-dot", 17, "#257de0"), "<b>Record</b>", "You record 50 demonstrations of one task and can review each one."],
        [icon("upload", 17, "#257de0"), "<b>Share</b>", "One action puts a dataset on Hugging Face, and it opens in the online viewer."],
        [icon("graduation-cap", 17, "#257de0"), "<b>Train</b>", "One action rents a Nebius GPU, trains, saves the policy, and <b>switches the machine off</b>."],
        [icon("bot", 17, "#257de0"), "<b>Run</b>", "The trained policy moves the follower, and we note the success rate over 10 tries."],
        [icon("box", 17, "#257de0"), "<b>Simulate</b>", "A 3D twin copies the real arm live and can replay any recording."]], [6, 16, 78])}
    <h2>What we will not do</h2>
    <ul><li>Rewrite LeRobot's drivers, policies or dataset format. We call them.</li><li>Train on the laptop, except a 10-step test that checks the settings.</li><li>Add ROS 2.</li></ul>
    <h2>How it fits with your chess project</h2>
    <p>Keep two repositories. <b>RobotPlayground</b> is the tool. <b>Modern-Robot-Learning</b> is where the chess-playing research lives and uses the tool.</p></section>"""


MODULES = [
    ("id-card", "Registry", "What is plugged in?", "The address book of so100-fc. Recognises each arm by its serial number and finds its current port.",
     ("usb", "USB devices"), ("bot", "so100-fc, ready to use"), "Devices", "1"),
    ("stethoscope", "Doctor", "Where does it break?", "Tests the chain from cable to movement, stops at the first problem and says how to fix it.",
     ("cable", "An arm or camera"), ("list-checks", "Result + next step"), "Doctor log", "2"),
    ("joystick", "Session", "Make it move and record", "Starts teleoperation, recording and replay with your saved settings.",
     ("hand", "Your movements"), ("video", "Demonstrations"), "Session", "3 and 6"),
    ("upload", "Hub", "Keep it and share it", "Sends datasets and policies to Hugging Face and brings them back.",
     ("database", "Local dataset"), ("globe", "Online dataset"), "Data", "7"),
    ("cloud", "Cloud", "Rent a GPU, then stop it", "Starts a Nebius machine, trains, shows the cost, and always switches it off.",
     ("database", "Dataset"), ("brain", "Trained policy"), "Train", "8"),
    ("satellite-dish", "Remote", "Think far away, move here", "The policy thinks on a Nebius GPU while the laptop keeps control of the motors.",
     ("camera", "Camera + joints"), ("move-3d", "Next moves"), "Session", "9"),
    ("box", "Sim", "Try it without risk", "A 3D twin of so100-fc that copies, replays or tests a policy.",
     ("activity", "Joint angles"), ("rotate-3d", "3D twin"), "Sim", "10"),
    ("app-window", "Web app", "See and control it all", "The six screens. It only shows what the other modules do; it has no robot logic of its own.",
     ("layers", "All modules"), ("monitor", "Six screens"), "All", "4 onwards"),
]


def modules():
    cards = "".join(f"""<div class="mod"><div class="mh"><div class="badge">{icon(ic, 23)}</div><div><h3>{n}</h3><div class="q">{q}</div></div></div><p>{d}</p>
        <div class="io"><div>{icon(a[0], 17)}{a[1]}</div><div class="ar">{icon("arrow-right", 13)}</div><div class="me">{icon(ic, 17)}{n}</div><div class="ar">{icon("arrow-right", 13)}</div><div>{icon(b[0], 17)}{b[1]}</div></div>
        <div class="ft">{tag("Screen: " + s)}{tag("Built in slice " + sl)}</div></div>""" for ic, n, q, d, a, b, s, sl in MODULES)
    pl = lambda i, t: f'<div class="pl">{icon(i, 13)}{t}</div>'
    arch = f"""<div class="arch"><div class="place"><h3>{icon("container", 16)}Your laptop</h3><small>Everything runs in one Docker container, next to the arms</small>
        {pl("app-window", "Web app")}{pl("id-card", "Registry")}{pl("stethoscope", "Doctor")}{pl("joystick", "Session")}{pl("box", "Sim")}</div>
        <div class="flowcol"><div>recordings{RIGHT}</div><div>trained policy{LEFT}</div></div>
        <div class="place"><h3>{icon("globe", 16)}Hugging Face</h3><small>The shared shelf. Free for public files</small>{pl("database", "Datasets")}{pl("brain", "Policies")}{pl("monitor", "Demo page (Space)")}</div>
        <div class="flowcol"><div>recordings{RIGHT}</div><div>trained policy{LEFT}</div></div>
        <div class="place"><h3>{icon("cloud", 16)}Nebius</h3><small>A rented GPU, on only when needed</small>{pl("graduation-cap", "Training")}{pl("satellite-dish", "Remote policy")}</div></div>
        <div class="live">{icon("activity", 16)}<span><b>Live control, only while a remote policy runs:</b> the laptop sends camera images and joints to Nebius and gets the next moves back, over Zenoh.</span></div>"""
    return sec("The modules, one picture each", "A") + f"""<p>Each card reads from left to right: what goes in, the module, and what comes out.</p><div class="mods">{cards}</div></section>
    <section><h2 style="margin-top:0">Where the modules live</h2>{arch}<p class="cap">Files never travel directly between the laptop and Nebius. They always pass through Hugging Face, so there is one place to look.</p>
    <h2>One profile file describes so100-fc</h2>
    <p>This file is what ends the “fresh start” every time. It holds no passwords, so it can be saved in the repository.</p>
    {pre('''# profiles/so100-fc.yaml
name: so100-fc
arms:
  leader:                              # the arm you move by hand
    type: so100_leader
    usb_serial: "to confirm in slice 1"
    calibration: so100-fc
  follower:                            # the arm that does the work
    type: so100_follower
    usb_serial: "to confirm in slice 1"
    calibration: so100-fc
    max_step_degrees: 10               # safety limit, your decision in slice 3
cameras:
  front: { usb_id: "0c45:671b", width: 640, height: 480, fps: 30, format: MJPG }
hugging_face: { user: cuycorp }
nebius: { gpu: L40S, max_hours: 6 }''', "profiles/so100-fc.yaml", "id-card")}
    <p class="cap">Both arms can use the calibration name so100-fc because LeRobot keeps leader and follower files in separate folders.</p></section>"""


APP_C = [("Time to build", 20), ("Ease of use", 20), ("Easy updates", 15), ("USB access", 10), ("Video + 3D", 10), ("Your skills", 10), ("Fits Docker", 10), ("Other devices", 5)]
APP_O = [("Web app on your laptop", [5, 4, 5, 4, 4, 5, 5, 5], "One codebase you already know how to write. Opens in the browser."),
         ("Electron desktop app", [3, 5, 3, 4, 5, 4, 2, 1], "Same screens plus a packaged browser, installers and updates to maintain."),
         ("Tauri desktop app", [3, 5, 3, 4, 3, 4, 2, 1], "Smaller than Electron. Adds Rust, and uses the system browser engine on Linux."),
         ("Qt desktop app (Python)", [2, 4, 2, 5, 4, 2, 2, 1], "Direct hardware access, but every screen is built from scratch in a new toolkit.")]


def webdesk():
    w, d, e = chip("g", "Web"), chip("n", "Desktop"), chip("n", "Equal")
    return sec("Web app or desktop app?", "A") + f"""
    <p class="lead"><b>Recommendation: a web app that runs on your own laptop.</b> You start it with one command and open {code("http://localhost:8000")}. It is not on the internet;
    only your laptop can reach it.</p>
    {scored(APP_C, APP_O)}
    <p class="cap">Ratings from 1 (poor) to 5 (excellent), darker is better. The score is the weighted average, out of 100. The ratings are my judgement for your situation; change a weight and the order may change.</p>
    <h2>Aspect by aspect</h2>
    {table(["Aspect", "Web app", "Desktop app", "Better"], [
        ["<b>Time to build</b>", "Screens only. Changes appear as soon as you save.", "Screens, plus packaging, installers and signing.", w],
        ["<b>Starting it</b>", "One command, then a browser tab.", "Double-click an icon.", d],
        ["<b>Updating it</b>", "Get the new code, restart, refresh the page.", "Build and install a new version each time.", w],
        ["<b>Reaching the arms</b>", "Python in Docker talks to USB; the browser never does.", "It also needs the same Python part, as LeRobot is Python.", e],
        ["<b>Docker</b>", "Natural fit: one container with everything.", "Windows inside Docker are awkward, so part must live outside.", w],
        ["<b>Phone or tablet</b>", "Possible later on your home network.", "No.", w],
        ["<b>If the window closes</b>", "The Python part keeps running, so it must stop the arms safely.", "The same care is needed.", e],
        ["<b>Working offline</b>", "Yes, for the arms, recording and Sim.", "Yes.", e]], [20, 33, 34, 13])}
    {callout("You can still have the desktop feeling", "Chrome can install a local web app as its own window with an icon (“Install app”). That covers the main advantage of a desktop app with almost no extra work.", "g", "app-window")}
    <p><b>When to change our mind:</b> if you want to give the app to people who do not use Docker. The same screens could then be wrapped in Electron or Tauri, so nothing is lost.</p>
    <p><b>What does not work:</b> hosting the app on a Hugging Face Space. A website in the cloud cannot reach the USB cables on your desk.</p></section>"""


DEC = [
    ("How to talk to the arms", [("SO-100 now", 25), ("Shows failures", 20), ("Remembers", 20), ("You learn", 15), ("Low effort", 10), ("Support", 10)],
     [("RobotPlayground on LeRobot", [5, 5, 5, 5, 2, 3], "We own the profile and the checks; LeRobot moves the arms."),
      ("LeRobot commands alone", [5, 4, 1, 4, 3, 5], "Reliable, but you retype ports and names every time."),
      ("phosphobot", [4, 2, 4, 2, 4, 3], "Polished, but a separate system with its own ideas."),
      ("LeLab", [3, 1, 3, 2, 4, 4], "Saves port names that change. See sections 1 and 3.")]),
    ("Where to train", [("Cost", 20), ("Speed", 30), ("Easy setup", 15), ("HF fit", 10), ("You learn", 10), ("Big models", 15)],
     [("Nebius H100", [3, 5, 3, 4, 5, 5], "$4.50/h. For large policies such as SmolVLA or pi0."),
      ("Nebius L40S, can be interrupted", [5, 4, 2, 4, 5, 3], "About $0.75/h. Needs frequent saves and a resume step."),
      ("Nebius L40S", [4, 4, 3, 4, 5, 3], "About $1.55/h. <b>Start here:</b> enough for ACT, with no surprises."),
      ("Hugging Face Jobs", [2, 4, 5, 5, 3, 4], "Simplest, but does not use your Nebius credits."),
      ("Colab (free)", [5, 2, 4, 3, 2, 1], "Sessions stop. Fine for a tutorial."),
      ("This laptop", [5, 1, 5, 4, 2, 1], "About 7 days per run. Only for 10-step tests.")]),
    ("How a remote policy talks to the arm", [("Works today", 25), ("Simple", 25), ("Reaches cloud", 20), ("Room to grow", 15), ("LeRobot fit", 15)],
     [("LeRobot remote inference (Zenoh)", [4, 4, 5, 5, 5], "Built into LeRobot 0.7. Zenoh is free and open source."),
      ("Older LeRobot method (gRPC)", [3, 4, 5, 2, 1], "Only in older versions; removed in 0.7."),
      ("ROS 2", [1, 1, 3, 5, 2], "Powerful but heavy: a long detour for one robot.")]),
    ("Simulation", [("Runs here", 30), ("SO-100 model", 20), ("LeRobot fit", 20), ("You learn", 15), ("Easy setup", 15)],
     [("MuJoCo", [5, 5, 5, 4, 4], "Runs on the processor. An SO-ARM100 model already exists."),
      ("URDF Studio", [4, 4, 3, 4, 3], "Use it beside MuJoCo, to build and edit scenes."),
      ("PyBullet", [4, 4, 2, 2, 4], "Works, but has less current robot-learning material."),
      ("Genesis", [2, 3, 3, 4, 3], "Slow without a GPU."),
      ("Isaac Sim", [1, 4, 3, 5, 1], "Needs a strong NVIDIA card. Not possible here.")]),
]


def compare():
    out = sec("The other choices, compared", "A") + '<p>Ratings from 1 (poor) to 5 (excellent), darker is better. The score is the weighted average, out of 100.</p>'
    for i, (t, c, o) in enumerate(DEC):
        out += f'<div class="keep"><h2>{t}</h2>{scored(c, o)}</div>'
        if i == 1:
            out += ('<p class="cap">H100 scores highest because it suits every policy size. For a first ACT policy the L40S is enough and costs about a third. Prices from the Nebius documentation, checked on '
                    '19 December 2026; interruptible prices change during the day. Both cards are offered only in the region eu-north1.</p>')
    out += callout("Zenoh: the answer has changed since version 1", "Version 1 said there was no official link between Zenoh and LeRobot, and left it for last. LeRobot 0.7 now uses Zenoh for its remote "
                   "policies. So Zenoh arrives by itself in slice 9, at no cost, and we write no Zenoh code.", "g", "radio")
    out += f"""<div class="keep"><h2>Which LeRobot version?</h2>{table(["Version", "Pros", "Cons", "Verdict"], [
        ["0.5.2<br><small>on your laptop</small>", "The one you have used", "Never released, so Docker cannot install it by version number. Older remote method.", chip("n", "Leave as it is")],
        ["<b>0.7.0</b><br><small>November 2026</small>", "Released. Built and tested here in Docker with your camera and calibration. Built-in remote policies.", "Some commands differ from 0.5.2", chip("g", "Use this one")],
        ["0.7.1<br><small>10 December 2026</small>", "Newest fixes", "Nine days old, not tested here", chip("n", "Later")]], [17, 36, 30, 17])}
        <p>The version is one line in the {code(".env")} file. Your existing installation is not touched.</p></div></section>"""
    return out


def screens():
    out = sec("The app, screen by screen", "A") + f"""
    <p class="lead">Six screens, one per tab. On each one, plain words come first and technical codes come last, as small tags.</p>
    <h2>Three colours, with one meaning everywhere</h2>
    <div class="leg3"><div class="g"><b>{icon("circle-check", 17, "#0a7d1c")}Green: running or ready</b>It works. For Nebius: a GPU machine is on, and costs money.</div>
    <div class="r"><b>{icon("circle-x", 17, "#b3261e")}Red: not running</b>It is off, not connected, or it failed. The text beside it says which.</div>
    <div class="y"><b>{icon("hand", 17, "#7a5200")}Yellow: needs a step from you</b>Something only you can do, such as adding a key or switching on the power.</div></div>
    <p>Grey means “for information” or “waiting for an earlier step”. Every colour comes with an icon and a word, so the meaning never depends on colour alone.</p>
    <h2>The same status in different situations</h2>
    {table(["Item", "Green", "Red", "Yellow: your step"], [
        ["<b>Nebius</b><br><small>the rented GPU</small>", chip("g", "Running · $1.55/h"), chip("r", "Not running · $0/h"), chip("y", "Add key file")],
        ["<b>Hugging Face</b><br><small>where files are kept</small>", chip("g", "Connected"), chip("r", "Cannot be reached"), chip("y", "Add token")],
        ["<b>Arm</b><br><small>leader or follower</small>", chip("g", "Ready"), chip("r", "Not connected"), chip("y", "Switch on power")],
        ["<b>Camera</b><br><small>what the policy sees</small>", chip("g", "Live"), chip("r", "Not connected"), chip("y", "Pick a role")],
        ["<b>Calibration</b><br><small>saved joint limits</small>", chip("g", "Loaded"), chip("r", "File missing"), chip("y", "Calibrate now")]], [25, 25, 25, 25])}
    <h2>What every screen has in common</h2>
    <ul><li><b>Top bar:</b> the robot's name and the state of the arms, Hugging Face and Nebius, always visible.</li><li><b>Boards:</b> a name, one line saying what it is for, then labelled rows.</li>
    <li><b>Next step:</b> if you must do something, it is written in a yellow box with a button.</li></ul>
    <p class="cap">The next six pages are design drawings with example data, not photos of a finished app.</p></section>"""
    for i, (name, q, fn, notes) in enumerate(SCREENS, 1):
        out += (f'<section class="wide"><h1>Screen {i} of 6: {name}</h1><p class="lead">{q}</p>{fn()}'
                f'<div class="notes">{"".join(f"<div>{n}</div>" for n in notes)}</div></section>')
    return out


# ================================================================== PART B
DOCKERFILE = '''FROM python:3.12-slim
ARG LEROBOT_VERSION=0.7.0
RUN apt-get update && apt-get install -y --no-install-recommends \\
      gcc libc6-dev linux-libc-dev \\
      ffmpeg libgl1 libglib2.0-0 usbutils v4l-utils psmisc \\
  && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
RUN uv pip install --system --torch-backend=cpu \\
      "lerobot[feetech,core-scripts]==${LEROBOT_VERSION}" \\
      fastapi uvicorn pyudev
RUN useradd --create-home --uid 1000 rp
USER rp
WORKDIR /app'''
COMPOSE = '''services:
  app:
    build:
      context: .
      args: { LEROBOT_VERSION: "${LEROBOT_VERSION}" }
    env_file: .env                        # your keys
    ports: ["127.0.0.1:8000:8000"]        # only this laptop can open the app
    volumes:
      - /dev:/dev                         # see arms and cameras, even after a replug
      - ${HOME}/.cache/huggingface:/home/rp/.cache/huggingface   # calibration, datasets
      - ${HOME}/.nebius:/keys:ro          # Nebius key file, read-only
      - ./profiles:/app/profiles          # so100-fc.yaml
    device_cgroup_rules:
      - "c 166:* rmw"                     # allow serial adapters (the arms)
      - "c 81:* rmw"                      # allow cameras
    group_add: ["20", "44"]               # Linux groups: dialout, video'''
ENV = '''# .env.example  ->  copy to .env and fill in. Never commit .env
RP_ROBOT=so100-fc
LEROBOT_VERSION=0.7.0

HF_TOKEN=                    # huggingface.co/settings/tokens, type "write"

NEBIUS_PROJECT_ID=           # Nebius console, project page
NEBIUS_KEY_FILE=so100-fc-credentials.json    # name of the file in ~/.nebius'''


def setup():
    return sec("The base: Docker and the .env file", "B") + f"""
    <p class="lead">Docker keeps LeRobot and the app in one sealed box, so a system update cannot break them. The {code(".env")} file keeps your keys in one place, outside the code.</p>
    <h2>Which file does what</h2>
    {table(["File", "What it holds", "Saved in Git?"], [
        [code("Dockerfile"), "The recipe: Python, LeRobot 0.7.0, tools", chip("g", "Yes")], [code("compose.yaml"), "How to start it, and which devices it may use", chip("g", "Yes")],
        [code("profiles/so100-fc.yaml"), "Your robot: serial numbers, camera, limits", chip("g", "Yes")], [code(".env.example"), "The list of keys, with no values", chip("g", "Yes")],
        [code(".env"), "<b>Your real keys</b>", chip("r", "Never")], [code("~/.nebius/…credentials.json"), "<b>The Nebius key file</b>, kept outside the repository", chip("r", "Never")]], [32, 50, 18])}
    {pre(ENV, ".env.example", "key")}
    <h2>Keys you need to provide</h2>
    {table(["Key", "Needed from", "What you see until then", "Where to get it"], [
        ["Hugging Face token", "Slice 7", chip("y", "Add token"), "huggingface.co, Settings, Access Tokens, type “write”"],
        ["Nebius project ID", "Slice 8", chip("y", "Add project ID"), "Nebius console, project page"],
        ["Nebius key file", "Slice 8", chip("y", "Add key file"), "Created once for a “service account” (a user for programs)"]], [21, 14, 23, 42])}
    {callout("Nebius uses a key file, not a short API key", "In a container, Nebius logs in with a small file that contains a private key. So <code>.env</code> holds the file's <b>name</b>, and the file itself stays in <code>~/.nebius</code>.", "y", "file-key")}
    {pre(DOCKERFILE, "Dockerfile", "container")}{pre(COMPOSE, "compose.yaml", "layers")}
    <h2>What has been tested on your laptop</h2>
    {table(["Test", "Result"], [
        ["This Dockerfile builds (2.8 GB, LeRobot 0.7.0)", chip("g", "Passed")], ["The container sees the same USB device list as Linux", chip("g", "Passed")],
        ["The container reads a 640 × 480 picture from your webcam", chip("g", "Passed")], ["Both calibration files load under the name so100-fc, 6 joints each", chip("g", "Passed")],
        ["The container opens the arms' serial ports", chip("y", "Plug in the arms") + " tested in slice 1"], ["Login to Nebius from the container", chip("y", "Add key file") + " tested in slice 8"]], [68, 32])}
    <p class="cap">Container numbers explained: 166 and 81 are how Linux labels serial adapters and cameras. Without those two lines the container can see the devices but is not allowed to open them; I confirmed this with the camera.</p></section>"""


SL = [("container", "Base", 0), ("usb", "See the arms", 1), ("settings", "Talk to motors", 1), ("joystick", "First move", 1), ("app-window", "First screens", 1), ("camera", "Camera", 0),
      ("circle-dot", "Record", 1), ("upload", "Share", 0), ("graduation-cap", "Train", 0), ("brain", "Run policy", 1), ("box", "Sim twin", 1)]


def overview():
    tr = "".join(f'<div class="{"arm" if a else ""}">{icon(i, 17)}<em>{n}</em>{t}</div>' for n, (i, t, a) in enumerate(SL))
    return sec("How we work: one slice at a time", "B") + f"""
    <p class="lead">A slice is a thin piece that works from end to end. Each one finishes with something you can see move, read or click. We do it together with the arms connected, and only start the next slice when this one passes.</p>
    <div class="track">{tr}</div><p class="cap">Blue: needs the arms connected. Slice 10 can start any time after slice 3.</p>
    {table(["Step", "Who", "What happens"], [
        ["1. Build", "Claude, with you", "The smallest code for this slice. You write the part marked “your decision”."],
        ["2. Plug in", "You", "You connect the arms and say what you see: lights, sounds, movement."],
        ["3. Run", "Together", "We run one command and compare the result with “you should see”."],
        ["4. Fix", "Together", "If it differs, we use the “if it fails” table and change one thing at a time."],
        ["5. Keep", "Claude", "The cause and fix become a new check in the Doctor, so it is caught next time."]], [15, 20, 65])}
    {callout("Before any slice that moves the arm", "Clear the table around the follower. Keep one hand near its power switch. Switching off the power makes the arm drop, so support it or keep it low.", "y", "hand")}
    {table(["Slice", "Result you can see", "Module", "Screen"], [
        ["0 Base", "One command starts the container and lists the missing keys", "none", "none"], ["1 See the arms", "Both arms listed by role, whatever port they use", "Registry", "none"],
        ["2 Talk to motors", "“6 of 6 motors answer” for each arm", "Doctor", "none"], ["3 First move", "The follower copies the leader", "Session", "none"],
        ["4 First screens", "The same checks in the browser", "Web app", "Devices, Doctor log"], ["5 Camera", "Live picture in the app", "Registry, Doctor", "Devices"],
        ["6 Record", "5 demonstrations, replayed by the arm", "Session", "Session"], ["7 Share", "Your dataset opens online", "Hub", "Data"],
        ["8 Train", "A trained policy, and the GPU switched off", "Cloud", "Train"], ["9 Run policy", "The arm does the task alone", "Remote", "Session"], ["10 Sim twin", "A 3D arm copies the real one", "Sim", "Sim"]], [19, 45, 18, 18])}</section>"""


def slice_(n, name, goal, build, you, see, fails, cmd=None, yours=None, arms=True):
    li = lambda xs, t="ul": f"<{t}>" + "".join(f"<li>{x}</li>" for x in xs) + f"</{t}>"
    ic = SL[n][0]
    a = tag("Arms connected") if arms else tag("No arms needed")
    y = f'<div class="yours">{icon("hand", 12)} <b>Your decision:</b> {yours}</div>' if yours else ""
    return f"""<div class="slice"><div class="sh"><div class="sn">{n}</div>{icon(ic, 22, "#257de0")}<div><h3>{name}</h3><small>{goal}</small></div><span class="sp"></span>{a}</div><div class="sb">
      <div class="duo"><div><h4>{icon("wrench", 12)}We build</h4>{li(build)}</div><div><h4>{icon("hand", 12)}You do</h4>{li(you, "ol")}</div></div>
      {pre(cmd) if cmd else ""}<h4>{icon("eye", 12)}You should see</h4><ul><li>{see}</li></ul>
      <h4>{icon("stethoscope", 12)}If it fails</h4>{table(["What you see", "Likely cause", "What we try"], fails, [30, 30, 40])}{y}</div></div>"""


def slices():
    c = code
    return sec("The slices", "B") + "<p>Commands that start with <code>rp</code> are the ones we will write. All other commands exist today.</p>" + "".join([
        slice_(0, "Base", "The box starts and tells you which keys are missing", ["The Dockerfile, compose.yaml and .env.example from section 9", "A command that checks the settings: " + c("rp status")],
               ["Copy .env.example to .env", "Leave the keys empty for now"], "LeRobot 0.7.0 in green; Hugging Face and Nebius in yellow with the step you need to do. Neither is needed yet.",
               [["“Permission denied” on Docker", "Docker is not running", c("systemctl status docker")], ["Files in the cache cannot be written", "User number differs from 1000", "Compare " + c("id -u") + " with the Dockerfile"]],
               "mkdir -p ~/.nebius && cp .env.example .env\ndocker compose build\ndocker compose run --rm app rp status", arms=False),
        slice_(1, "See the arms", "Know which arm is which, whatever port they get", ["The Registry: list USB adapters by serial number", "Saving roles to so100-fc.yaml"],
               ["Plug in <b>only the leader</b> and its power", "Run the command, note the serial number", "Plug in the follower, run again", "Swap the cables and run a third time"],
               "The same role for each arm all three times, even when the port name changes.",
               [["No adapter listed", "Charge-only cable, or a bad USB port", "Another cable, then another port; watch " + c("journalctl -kf")], ["Listed outside Docker, not inside", "The /dev line is missing in compose.yaml", "Check the volumes section"],
                ["“Operation not permitted”", "The 166 rule is missing", "Check device_cgroup_rules"], ["Your phone appears", "Phones also look like serial ports", "We only accept adapters with USB ID 1a86:55d3"]],
               "ls -l /dev/serial/by-id/                 # what Linux sees\ndocker compose run --rm app rp devices   # what we make of it"),
        slice_(2, "Talk to the motors", "Every joint answers, with a healthy voltage", ["The Doctor: checks 1 to 6 of the chain", "Evidence and a next step for each check"],
               ["Close LeLab and phosphobot", "Switch on both power supplies", "Run the check; then unplug one motor cable on purpose and run it again"],
               "6 of 6 motors on each arm. With the cable out, the Doctor names the first motor that is missing.",
               [["0 of 6 answer", "No power, or the first cable is loose", "Check the power supply, then the cable to motor 1"], ["Only 1 to 3 answer", "Cable between motors 3 and 4", "Reseat that cable, with the power off"],
                ["“Port busy”", "Another program holds the arm", c("fuser -v /dev/ttyACM*") + " names it"], ["Answers come and go", "Weak supply or worn cable", "Read the voltage while the arm moves"]],
               "docker compose run --rm app rp doctor",
               "write the 5 to 10 lines that turn “which motors answered + voltage” into one clear message. You choose what counts as a warning and what as a failure."),
        slice_(3, "First move", "The follower copies the leader, with nothing to type in", ["Calibration copied to the name so100-fc (originals stay)", "The Session module: " + c("rp teleop")],
               ["Put both arms in a similar, relaxed pose", "Run for 10 seconds, one hand at the power switch", "Move one joint at a time"],
               "The follower mirrors every joint smoothly. Then unplug, replug in another order, and it starts again in under 30 seconds.",
               [["The arm jumps at the start", "The arms started in different poses", "Stop, match the poses, lower the speed limit"], ["One joint is offset or reversed", "That calibration is old or belongs to the other arm", "Calibrate that arm again (6 joints)"],
                ["“Incorrect status packet”", "A short communication error", "LeRobot 0.7 retries by itself; if it repeats, check cables"], ["Movement is late", "Camera or display slows the loop", "Try without camera first"]],
               "cd ~/.cache/huggingface/lerobot/calibration\ncp -n robots/so_follower/*_follower.json      robots/so_follower/so100-fc.json\ncp -n teleoperators/so_leader/*_leader.json  teleoperators/so_leader/so100-fc.json\ndocker compose run --rm app rp teleop --seconds 10",
               "how far a joint may move in one step. Small is safe but slow to follow; large is quick but can hit the table."),
        slice_(4, "First screens", "The checks you trust, now in the browser", ["FastAPI serving the Registry and Doctor results", "The Devices and Doctor log screens in React"],
               ["Open the app with both arms ready", "Unplug the follower and watch", "Plug it back in"], "The follower's board turns red within about 2 seconds and green again after the replug. The Doctor log shows the same text as the terminal.",
               [["The page does not open", "Port 8000 is taken", c("ss -ltnp | grep 8000")], ["The board does not change", "Live updates are not arriving", "Compare with " + c("rp devices") + "; same result means the screen is at fault"]],
               "docker compose up        # then open http://localhost:8000",
               "in which order boards appear, and what each yellow message tells you to do."),
        slice_(5, "Camera", "A steady picture that keeps its name", ["Camera discovery in the Registry, a camera check in the Doctor", "Live picture on the Devices screen"],
               ["Point the webcam at the table", "Later: plug a wrist camera into a USB 3 port"], "A live 640 × 480 picture at 30 frames per second, named “front”.",
               [["“Operation not permitted”", "The 81 rule is missing", "Check device_cgroup_rules"], ["Slow or broken picture", "Uncompressed format fills the USB line", "Use MJPG; move one camera to another port"], ["The wrong camera appears", "Camera numbers change too", "Choose by USB path, not by number"]],
               "docker compose run --rm app rp doctor --camera front", arms=False),
        slice_(6, "Record", "Five good demonstrations, replayed by the arm", ["Record and replay in the Session module", "The Session screen with joint bars"],
               ["Choose a simple task: one cube, one box", "Record 5 short demonstrations", "Replay one with the cube in the same place"], "The arm repeats your movement and roughly moves the cube. No missing frames.",
               [["Pauses between episodes", "Video is being compressed", "Normal; if long, try a lighter video format"], ["The dataset name has a date added", "LeRobot 0.7 does this by default", "Keep it, or set " + c("no_stamp")], ["Replay misses the cube", "Cube or base moved", "Mark both positions with tape"]],
               "docker compose run --rm app rp record --task \"Pick up the cube and put it in the box\" --episodes 5",
               "the first task and its wording. Later policies read this sentence, so write it as an instruction."),
        slice_(7, "Share", "Your dataset is safe online", ["The Hub module: upload, download, dataset description", "The Data screen"],
               ["Create a “write” token and put it in .env", "Choose public or private", "Record up to 50 episodes, remove bad ones"], "Hugging Face turns from yellow to green, and the dataset opens in the online viewer.",
               [["“401 Unauthorized”", "Token missing, expired or read-only", "New token with write access, restart the app"], ["Upload stops halfway", "Network", "Run it again; finished files are skipped"]],
               "docker compose run --rm app rp push so100_pick_cube", "what makes an episode bad enough to delete.", arms=False),
        slice_(8, "Train on Nebius", "A trained policy, and a machine that is off again", ["The Cloud module: start, watch, stop, with the Nebius command added to the container", "Two independent safety stops", "The Train screen"],
               ["Create the Nebius service account, with the right to stop machines, and its key file", "Check your credit and its end date", "Approve the first paid run"], "Green while it runs, the cost counting up, then the policy on Hugging Face and Nebius back to red: not running, $0/h.",
               [["Login fails", "Wrong file name, or the account has no rights", "Check NEBIUS_KEY_FILE and the account's group"], ["No GPU available", "L40S is sold out in eu-north1", "Try later, or the interruptible type"],
                ["Error rises or stays flat", "Too few or inconsistent demonstrations", "Review episodes before paying for more hours"], ["<b>Still charged after “shutdown”</b>", "Nebius restarts a machine that is shut down from inside Linux", "Always stop it with " + c("nebius compute instance stop")]],
               "docker compose run --rm app rp train so100_pick_cube --steps 10 --on laptop   # free test\ndocker compose run --rm app rp train so100_pick_cube --on nebius              # paid",
               "the spending limit per run, in hours and in dollars.", arms=False),
        slice_(9, "Run the policy", "The arm does the task alone", ["Run a policy on the laptop with " + c("lerobot-rollout"), "The Remote module: the policy on Nebius, the motors here"],
               ["Put the cube where you recorded it", "Start with a low speed limit, hand at the switch", "Do 10 tries and note each result"], "The arm reaches for the cube. Any success rate above zero is a real first result.",
               [["It moves, pauses, moves", "Decisions take too long here", "Use the remote policy on Nebius"], ["It reaches the wrong place", "Camera moved since recording", "Put the camera back; compare with a recorded frame"],
                ["The remote policy is refused", "Robot description differs on both sides", "Same joint units, order and camera names on both"], ["Connection fails", "The port is closed on purpose", "Connect through an SSH tunnel to port 7447"]],
               "docker compose run --rm app rp run act_so100_pick_cube --on laptop\ndocker compose run --rm app rp run act_so100_pick_cube --on nebius",
               "what counts as a success: touched, lifted, or in the box?"),
        slice_(10, "Sim twin", "A 3D arm that copies the real one", ["The Sim module with the MuJoCo SO-ARM100 model", "The Sim screen: mirror, replay, try a policy"],
               ["Move the leader and watch both arms", "Hold the arm straight up and compare", "Optional: edit the table in URDF Studio"], "Real and simulated joints within a few degrees of each other.",
               [["One joint turns the wrong way", "Different sign in the model", "Flip it in the joint table"], ["A constant offset", "Different zero position", "Add the offset once, per joint"], ["The picture is slow", "3D is drawn by the processor", "Smaller picture, or 30 frames per second"]],
               "docker compose run --rm app rp sim --mirror", "how the model's zero position maps to your arm's."),
    ]) + "</section>"


def money():
    return sec("Spending Nebius credits safely", "B", "flow") + f"""
    {table(["What", "Price", "Example"], [
        ["L40S, normal", "About $1.55 per hour<br><small>$1.35 GPU, plus 8 CPU cores and 32 GB memory</small>", "First ACT policy, 2 to 6 hours: <b>about $3 to $9</b> (estimate)"],
        ["L40S, can be interrupted", "About $0.75 per hour, changes during the day", "The same run: about $2 to $5, if it can resume"],
        ["H100, normal", "$4.50 per hour", "Forgotten for one night of 8 hours: <b>$36</b>"],
        ["Disk of a stopped machine", "Still charged", "Delete the disk once the policy is on Hugging Face"]], [23, 38, 39])}
    {callout("Two safety stops, because one is not enough", "<b>Stop 1:</b> the laptop stops the machine when training ends, fails or is cancelled. <b>Stop 2:</b> the machine stops itself at the time limit, in case the laptop is asleep. "
             "Both use the Nebius command. A normal Linux shutdown does not work: Nebius treats it as a crash, restarts the machine and keeps charging.", "r", "timer")}</section>"""


def decide():
    return sec("What I need from you", "B") + f"""
    {table(["Decision", "Needed before", "My suggestion"], [
        ["Are both arms SO-100, or is one an SO-101?", "Slice 1", "Either works with the same driver"], ["First task to teach", "Slice 6", "One cube into one box, before any chess piece"],
        ["Datasets public or private?", "Slice 7", "Public, if the camera shows only the table"], ["How much Nebius credit, and until when?", "Slice 8", "Start with an L40S and a 6-hour limit"],
        ["A second camera on the wrist?", "Slice 6 or later", "Worth adding if grasping is unreliable"]], [42, 18, 40])}
    {callout("To start", "Bring both arms, their power supplies and USB cables. We do slice 0, then slice 1 with only the leader plugged in.", "y", "flag")}
    <h2>Sources</h2><p class="cap">LeRobot 0.5.2 and 0.7.0 and LeLab 0.1.0 source code, as installed on this laptop. LeRobot remote inference: huggingface.co/docs/lerobot/en/remote_inference. LeRobot releases: pypi.org/project/lerobot.
    Nebius login without a browser, prices, stopping machines, interruptible machines: docs.nebius.com/cli/no-browser, /compute/resources/pricing, /compute/virtual-machines/stop-start, /compute/virtual-machines/preemptible.
    Installing a local web app: developer.mozilla.org, “Making PWAs installable”. Docker Compose variables: docs.docker.com/compose. Laptop facts: kernel log, USB list, and processor timing tests from 29 November to 19 December 2026. Icons: Lucide (ISC licence).</p></section>"""


# ================================================================== assembly
def cover(pages):
    col = lambda p: "".join(f'<a href="#s{n}"><span>{n}. {t}</span><span>{pages.get(n, "")}</span></a>' for n, t, pp in TOC if pp == p)
    k = lambda i, b, t: f"<div>{icon(i, 20)}<b>{b}</b>{t}</div>"
    return f"""<section class="cover" style="break-before:auto"><h1>RobotPlayground</h1><p class="lead">Project definition, version 2. One app to connect, record, train and simulate your robot, <b>so100-fc</b>.</p>
    <p><small>{DATE}</small></p><div class="kpi">{k("app-window", "Local web app", "Runs in Docker on your laptop. LeLab is not used.")}{k("fingerprint", "Found by serial number", "Ports may change; the arms are still recognised.")}
    {k("cloud", "Training on Nebius", "About $3 to $9 for a first policy, with two safety stops.")}{k("layers", "Eleven small slices", "Each one tested with the arms before the next.")}</div>
    <div class="toc"><div><h3>Part A. Diagnosis and plan</h3>{col("A")}</div><div><h3>Part B. Implementation</h3>{col("B")}
    <h3 style="margin-top:9mm">What changed since version 1</h3><p style="font-size:8.6pt;margin-top:5px">Steps are separate from the diagnosis. Docker and .env are the base. New: all six screens, module pictures, web or desktop comparison, work in slices.
    Corrected: the cause of the LeLab problem, the LeRobot version, and Zenoh, which LeRobot now includes.</p></div></div></section>"""


def part(letter, title, text):
    return f'<section class="part"><p style="color:var(--blue);font-weight:600;font-size:12pt;margin:0 0 4pt">Part {letter}</p><h1>{title}</h1><p class="lead">{text}</p></section>'


def render(pages):
    TOC.clear()
    a = lelab() + machine() + diagnosis() + definition() + modules() + webdesk() + compare() + screens()
    b = part("B", "Implementation", "The actual steps: files, commands, and what to do with the arms connected. Nothing here has been installed in your project yet.") + setup() + overview() + slices() + money() + decide()
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>RobotPlayground: project definition v2</title><link rel="stylesheet" href="../style.css"></head>'
           f"<body>{cover(pages)}{a}{b}</body></html>")
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    src = os.path.join(HERE, "build", "report.html")
    open(src, "w").write(doc)
    subprocess.run([find_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={OUT}", "file://" + src], check=True, capture_output=True, timeout=120)
    text = subprocess.run(["pdftotext", "-layout", OUT, "-"], capture_output=True, text=True, check=True).stdout.split("\f")
    norm = lambda s: re.sub(r"\s+", " ", s)
    found = {}
    for n, t, _ in TOC:
        hits = [i for i, p in enumerate(text, 1) if i > 1 and norm(f"{n} {t}") in norm(p)]
        found[n] = hits[0] if hits else "?"
    return found, len(text) - 1


if __name__ == "__main__":
    pages, _ = render({})
    pages, count = render(pages)
    print("wrote", OUT, "|", count, "pages |", pages)
