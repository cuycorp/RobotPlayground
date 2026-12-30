"""Build docs/RobotPlayground_Project_Definition_v7.pdf (HTML -> PDF with headless Chrome).

    python3 docs/report/v7/build.py        # needs google-chrome and pdftotext, no Python packages
"""
import os
import re
import subprocess

import diagrams
from gui import LIMITS, SCREENS
from lib import HERE, arm_apart, callout, chip, code, find_chrome, icon, pre, scored, table, tag

OUT = os.path.normpath(os.path.join(HERE, "..", "..", "RobotPlayground_Project_Definition_v7.pdf"))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
repo_file = lambda *p: open(os.path.join(REPO, *p)).read()
DATE = "30 December 2026"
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
def machine():
    bars = [("Vision model, 1 camera", 348, 0), ("Vision model, 2 cameras", 800, 0), ("Decision model", 383, 0), ("Whole ACT policy", 1180, 1)]
    hb = "".join(f'<div>{n}{" <small>(estimate)</small>" if e else ""}</div><div class="tr"><i class="{"est" if e else ""}" style="width:{v / 1450 * 100:.1f}%"></i>'
                 f'<b style="left:calc({v / 1450 * 100:.1f}% + 6px)">{v:,} ms</b></div>' for n, v, e in bars)
    ok, no, mid = (lambda t="Yes": chip("g", t)), (lambda t="No": chip("r", t) if t != "No" else "<small>No</small>"), (lambda t: chip("n", t))
    return sec("What your laptop can and cannot do", "A") + f"""
    <p class="lead">The laptop is a good <b>robot controller</b> and a poor <b>AI trainer</b>. It has no graphics card usable for AI, so every training job goes to a rented GPU.</p>
    {table(["Part", "What you have", "What it means for this project"], [
        ["Processor", "Intel i7-8565U, 4 cores / 8 threads", "Good for moving the arms, recording and simulation. Slow for AI models."],
        ["Memory", "14 GB", "Enough. Close heavy browser tabs when recording and simulating together."],
        ["Free disk", "About 300 GB", "Room for thousands of short demonstrations."],
        ["USB", "All devices share one USB 2.0 connection", "Two arms, the phone and your mouse receiver need four sockets. A wrist camera would be a fifth, so a powered USB hub may be needed."],
        ["Software", "Ubuntu 25.10, Docker 29.4", "Docker is ready. We tested it with your camera and calibration files."]], [14, 34, 52])}
    <h2>How long one AI decision takes on this laptop</h2>
    <div class="hb">{hb}</div>
    <p class="cap">Measured on this processor, except the hatched bar, which adds the parts together. ACT plans 100 moves at once, which lasts 3.3 seconds at 30 moves per second.
    So about 1.2 seconds per decision can work for a first try. Training cannot: one step takes 6.4 s, so a 100,000-step run would take about 7 days.</p>
    <h2>Where each job runs</h2>
    {table(["Job", "Laptop", "Rented GPU", "Hugging Face"], [
        ["Move the arms, calibrate, record", ok("Yes, always here"), no(), no()],
        ["Store and share datasets and policies", mid("Local copy"), mid("Temporary"), ok("Main home")],
        ["Train a policy", no("Too slow"), ok(), mid("Possible, costs extra")],
        ["Run a small policy (ACT) on the arm", ok("Try first"), ok("If too slow"), no()],
        ["Run a large policy (SmolVLA, pi0)", no("Too slow"), ok(), no()],
        ["Simulate one arm in MuJoCo", ok("Yes, in the browser"), mid("Not needed"), no()]], [37, 21, 20, 22])}
    {callout("The rule", "Anything on a USB cable stays on the laptop. Anything needing a GPU goes to the rented machine. Anything worth keeping goes to Hugging Face.", "n", "lightbulb")}</section>"""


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
        ["<b>2. Names are reused</b><br>" + chip("r", "Contributes"), "On 19 December your phone was " + code("/dev/ttyACM0") + ", a name an arm had in November.", "A saved name can point to the wrong device."],
        ["<b>3. Robot saved half empty</b><br>" + chip("r", "Contributes"), "The robot saved in LeLab has no follower port, no calibration and no camera.", "It could not start even with the right port."],
        ["<b>4. No useful list of devices</b><br>" + chip("r", "Contributes"), "LeLab's code lists every terminal on the system (about 100 here) without saying which is an arm.", "You cannot see what is wrong."],
        ["<b>5. Two LeRobot versions</b><br>" + chip("n", "Risk"), "Your own copy is 0.5.2, a development version that was never released. LeLab brings 0.7.0.", "Commands and results can differ."]], [25, 47, 28])}
    <h2>What is not the cause</h2>
    <p>The USB driver, your permissions, and the SO-100 / SO-101 naming are all fine.</p>
    <h2>What we do not know yet</h2>
    <ul><li>Which adapter belongs to the leader and which to the follower. Their serial numbers are {code("5B14033769")} and {code("5876042951")}.</li>
    <li>Whether all 12 motors answer today, because the arms were not plugged in for this check.</li></ul>
    <p><b>LeLab is not part of RobotPlayground.</b> We use LeRobot directly, the library LeLab is built on. You can leave LeLab installed, but closed while we work.</p>
    {callout("What this means for the design", "Each adapter, the board on the arm, has a <b>serial number that never changes</b>. The USB cable has none. RobotPlayground finds an arm by its adapter's number and looks up the current port every time. The steps to do this are in Part B.", "n", "fingerprint")}</section>"""


# ================================================================== plan sections
YOU, DEF, OPEN = chip("g", "You chose"), chip("n", "My default"), lambda t="Decide": chip("y", t)


def definition():
    return sec("What we are building", "A") + f"""
    <p class="lead">RobotPlayground is an app that <b>remembers your robot</b>, <b>shows exactly where a connection breaks</b>, and takes you from a demonstration to a trained
    policy without retyping settings. Your robot is called <b>so100-fc</b> everywhere.</p>
    {callout("The first task: put the cube in the box", "One arm, one exterior camera, one cube, one box. The whole project is judged on this task: record it, train on it, and watch the arm do it alone.", "n", "target")}
    {table(["", "Goal", "We are done when"], [
        [icon("refresh-cw", 17, "#257de0"), "<b>Reconnect</b>", "You unplug and replug the arms in any order, and teleoperation starts in under 30 seconds with nothing to type in."],
        [icon("stethoscope", 17, "#257de0"), "<b>Explain</b>", "When something fails, the app names the failing step, shows the evidence and tells you what to do."],
        [icon("circle-dot", 17, "#257de0"), "<b>Record</b>", "You have 50 demonstrations of the cube task and can review each one."],
        [icon("upload", 17, "#257de0"), "<b>Share</b>", "The dataset is public on Hugging Face and opens in the online viewer."],
        [icon("coins", 17, "#257de0"), "<b>Budget</b>", "Before every paid run you read a training plan with its time and cost, and you decide. There is no fixed spending limit."],
        [icon("graduation-cap", 17, "#257de0"), "<b>Train</b>", "After you approve the plan, one action rents a GPU, trains, saves the policy and <b>switches the machine off</b>. Another provider can be used by changing one line."],
        [icon("bot", 17, "#257de0"), "<b>Run</b>", "The policy moves the follower, and we note how many of 10 tries put the cube in the box."],
        [icon("globe", 17, "#257de0"), "<b>Show</b>", "Anyone can open the live site, move a simulated so100-fc and watch your demonstrations."]], [6, 16, 78])}
    <h2>Words we use</h2>
    {table(["Word", "Meaning"], [
        ["<b>Arm</b>", "One physical SO-100 robot arm, with its six motors"], ["<b>Adapter</b>", "The board on an arm that joins its motors to the USB cable. It carries the serial number"],
        ["<b>Role</b>", "What an arm is for: leader (moved by hand) or follower (does the work)"], ["<b>Training run</b>", "One training of a policy on a rented GPU, from start to stop"],
        ["<b>Training plan</b>", "The overview of one training run that you read and approve before a GPU is rented"]], [20, 80])}
    <h2>What we will not do</h2>
    <ul><li>Rewrite LeRobot's drivers, policies or dataset format. We call them.</li><li>Train on the laptop, except a 10-step test that checks the settings.</li>
    <li>Control the real arms from the public site.</li><li>Use LeLab or ROS 2.</li></ul>
    <p>RobotPlayground stands on its own. It does not depend on any of your other robotics projects.</p></section>"""


def stack():
    lay = lambda i, t, ps: f'<div class="lay"><div>{icon(i, 18)}{t}</div><div>' + "".join(f'<span class="pill{" o" if p[0] == "?" else ""}">{p.lstrip("?")}</span>' for p in ps) + "</div></div>"
    T = lambda rows: table(["Part", "Choice", "What it does here", "Status"], rows, [17, 28, 38, 17])
    return sec("The technology stack", "A") + f"""
    <p class="lead">Everything the project uses, from the metal to the website. Yellow items still need an answer from you.</p>
    {lay("monitor", "What you see", ["React", "TypeScript", "Vite", "Tailwind + shadcn/ui", "Three.js", "MuJoCo (browser)", "uPlot"])}
    {lay("server", "The app engine", ["Python 3.12", "FastAPI", "Pydantic", "Typer", "SQLite"])}
    {lay("bot", "Robot software", ["LeRobot 0.7.0", "Feetech motor library", "PyTorch (CPU)", "OpenCV", "pyudev", "Zenoh"])}
    {lay("brain", "Learning", ["ACT policy", "Trackio charts", "LeRobot dataset v3"])}
    {lay("cloud", "Online services", ["SkyPilot", "Nebius", "Hugging Face", "GitHub Pages"])}
    {lay("container", "Runs on", ["Docker Compose", "Ubuntu 25.10"])}
    {lay("cable", "Hardware", ["2 × SO-100 arms", "Phone as exterior camera", "Dell laptop", "?Wrist camera", "Phone stand"])}
    <h2>Hardware</h2>{T([
        ["Arms", "<b>2 × SO-100</b>, leader and follower", "You move the leader; the follower copies it or runs a policy", YOU],
        ["Motors", "Feetech STS3215, 6 per arm", "One per joint, with position, load and temperature readings", chip("g", "You have it")],
        ["Arm adapters", "2 × WCH CH343, USB", "The board on each arm. Recognised by its serial number", chip("g", "You have it")],
        ["Power supplies", "One per arm, 5 V", "Feed the motors. USB powers only the adapter", chip("g", "You have it")],
        ["Exterior camera", "<b>Your Samsung phone</b>, by USB cable", "The only picture the first policy uses", YOU],
        ["Phone holder", "Your phone stand", "The phone must stay in the same place from recording to running", chip("g", "You have it")],
        ["Wrist camera", "Place kept empty in the design", "Close view of the gripper. Choices in section 7", OPEN("Decide later")],
        ["USB sockets", "4 needed now, 5 with a wrist camera", "2 arms, phone, mouse receiver", chip("g", "4 free")],
        ["Computer", "Dell Inspiron 7586, 14 GB memory", "Moves the arms, records, runs the app", chip("g", "You have it")],
        ["Training GPU", "NVIDIA L40S, 48 GB, rented", "Trains the policy. Not a purchase", DEF]])}
    <h2>Robot and learning software</h2>{T([
        ["Robot library", "<b>LeRobot 0.7.0</b>", "Drives the arms, records, trains and runs policies", YOU],
        ["Motors", "rustypot 1.16, pyserial 3.5", "Talk to the servos. Installed with LeRobot", "Comes with LeRobot"],
        ["AI engine", "PyTorch 2.15", "CPU version on the laptop, GPU version on the rented machine", "Comes with LeRobot"],
        ["Pictures", "OpenCV 4.13", "Reads the camera", "Comes with LeRobot"],
        ["Remote policy", "Zenoh 1.10", "Carries pictures and moves when the policy runs on a GPU", "Comes with LeRobot"],
        ["Phone link", "DroidCam + v4l2loopback 0.15", "Turns the phone into a normal Linux camera. Both already installed on the laptop", DEF],
        ["Finding devices", "pyudev 0.24", "Reads serial numbers and notices plugging in", DEF],
        ["First policy", "<b>ACT</b>", "Learns the cube task from your demonstrations", YOU],
        ["Training charts", "<b>Trackio 0.47</b>", "Error curve and speed, shown on a Hugging Face Space", YOU]])}
    <h2>App and website</h2>{T([
        ["App type", "<b>Web app</b>", "Runs on the laptop, opens in the browser", YOU],
        ["Engine", "FastAPI 0.168, Uvicorn 0.58", "Connects the screens to the robot", DEF],
        ["Settings check", "Pydantic 2.14", "Refuses a wrong profile before it reaches the arm", DEF],
        ["Terminal commands", "Typer 0.29", "The <code>rp</code> command", DEF],
        ["History", "SQLite, part of Python", "Past checks, runs and real costs", DEF],
        ["Screens", "React 19, TypeScript 7, Vite 8", "Builds both the local app and the live site", DEF],
        ["Look", "Tailwind 4, shadcn/ui, Lucide icons", "Boards, buttons, icons", DEF],
        ["Data and pages", "TanStack Query 5, React Router 8", "Live updates and tabs", DEF],
        ["Simulator", "<b>MuJoCo 4.2, browser version</b>", "Physics of the 3D arm, with no server", YOU],
        ["3D drawing and charts", "Three.js, uPlot", "Draws the arm, whole or in parts; draws joint curves", DEF],
        ["Arm model", "SO-ARM100 from MuJoCo Menagerie", "The 3D shapes and joints, for Arm specs and Sim. Free licence (Apache 2.0)", DEF]])}
    <h2 style="break-before:page">Cloud, delivery and quality</h2>{T([
        ["GPU layer", "<b>SkyPilot 0.15</b>", "One way to rent from many providers", YOU],
        ["First provider", "<b>Nebius</b>", "Uses your credits", YOU],
        ["Files", "<b>Hugging Face Hub</b>, public dataset", "Home of datasets, policies and charts", YOU],
        ["Live site", "<b>GitHub Pages</b>, public showcase", "Free for your repository, because it is public", YOU],
        ["Publishing", "GitHub Actions", "Rebuilds the site when the code changes", DEF],
        ["Packaging", "<b>Docker Compose, .env file</b>", "Two containers: the app, and the GPU module", YOU],
        ["Tests", "pytest, Vitest, Ruff", "Catch mistakes before the arm moves", DEF]])}
    {callout("What “My default” means", "These are ordinary, replaceable choices I made so that you do not have to answer forty questions. If you prefer another tool, tell me the line and I will change it.", "n")}
    <p class="cap">I checked that all Python parts install together, and that all web parts install together, on 19 December 2026. LeRobot and SkyPilot are already pinned to exact versions; the web parts will be pinned in slice 4.</p></section>"""


def livesite():
    ok, no, d = (lambda t: chip("g", t)), (lambda t: chip("r", t)), (lambda t: chip("n", t))
    return sec("The web app, and making it live", "A", "tight") + f"""
    <p class="lead"><b>Yes, it can be live on GitHub Pages, as a public showcase.</b> GitHub Pages can only deliver files to a browser. It cannot run Python or reach your USB cables.
    So the same app has two homes.</p>
    <div class="two"><div class="mod"><div class="mh"><div class="badge">{icon("monitor", 23)}</div><div><h3>On your laptop</h3><div class="q">The real control room</div></div></div>
    <p>Opens at <code>localhost:8000</code>. Controls the arms, records, rents GPUs. Only your laptop can reach it.</p></div>
    <div class="mod"><div class="mh"><div class="badge">{icon("globe", 23)}</div><div><h3>Live site</h3><div class="q">The public showcase</div></div></div>
    <p>Opens at <code>cuycorp.github.io/RobotPlayground</code>. A simulated arm, your recordings and your results, for everyone.</p></div></div>
    <h2>What works where</h2>
    {table(["Screen", "On your laptop", "On the live site"], [
        ["Start", ok("Credits, costs, next step"), d("Short introduction")], ["Devices", ok("Your real devices"), d("Recorded example")],
        ["Arm specs", ok("Your measured limits"), ok("3D view and model limits")], ["Session", ok("Move, record, replay"), no("No control of real arms")], ["Data", ok("Review, delete, upload"), ok("Watch public episodes")],
        ["Training plan", ok("Read, change, approve"), d("Example plan")], ["Train", ok("Watch, check, stop"), d("Past results and charts")], ["Sim", ok("Mirror, replay, try a policy"), ok("Full simulator")],
        ["Doctor log", ok("Real checks"), d("Recorded example")]], [20, 40, 40])}
    <h2>How it goes live</h2>
    <div class="flow"><div>{icon("save", 19)}<b>You approve a change</b>The code goes to GitHub</div><div class="ar">{icon("arrow-right", 14)}</div><div>{icon("settings", 19)}<b>GitHub builds it</b>In “demo” mode, with no keys</div><div class="ar">{icon("arrow-right", 14)}</div>
    <div class="hi">{icon("globe", 19)}<b>GitHub Pages shows it</b>New version online</div><div class="ar">{icon("arrow-right", 14)}</div><div>{icon("database", 19)}<b>The page loads data</b>From your public dataset on Hugging Face</div></div>
    <h2>Already tested</h2>
    {table(["Question", "Result"], [
        ["Can the SO-100 arm model run in a browser, from plain files?", ok("Passed") + " in Chrome; about 70 times faster than real time"],
        ["Can a GitHub Pages address read videos from a public Hugging Face dataset?", ok("Passed")],
        ["Is GitHub Pages free for this project?", ok("Yes") + " your repository is public"]], [58, 42])}
    {callout("Your repository is already public", "Everything in it can be read by anyone, including this document once it is uploaded. Keys stay in <code>.env</code>, which Git ignores. The phone's serial number also stays there. Keep faces, screens and papers out of the camera's view.", "y", "eye")}
    <p><b>Why not control the arms from the live site?</b> Chrome can allow a public page to talk to a program on your laptop, after asking you. But then every visitor's browser would hold code made to move a robot,
    and we would need extra protection. You chose the simpler and safer showcase. This can be revisited later.</p></section>"""


def calibration():
    x = lambda raw: 118 + raw / 4095 * 500
    def ruler(y, name, lo, hi, angle):
        return (f'<text x="0" y="{y + 11}" font-weight="600">{name}</text><rect x="{x(0)}" y="{y}" width="500" height="16" rx="4" fill="#eceff2"/>'
                f'<rect x="{x(lo):.0f}" y="{y}" width="{x(hi) - x(lo):.0f}" height="16" rx="4" fill="#9dc8f7"/>'
                f'<text x="{x(lo):.0f}" y="{y + 29}" text-anchor="middle" fill="#5c6670">{lo}</text><text x="{x(hi):.0f}" y="{y + 29}" text-anchor="middle" fill="#5c6670">{hi}</text>'
                f'<circle cx="{x(2500):.0f}" cy="{y + 8}" r="6" fill="#257de0" stroke="#fff" stroke-width="2"/><text x="{x(2500) + 11:.0f}" y="{y + 12}" font-weight="700" fill="#191919">{angle}</text>')
    svg = (f'<svg width="100%" viewBox="0 0 640 128" font-family="Inter" font-size="10.5" fill="#191919"><path d="M{x(2500):.0f} 14V116" stroke="#257de0" stroke-dasharray="3 3"/>'
           f'<text x="{x(2500):.0f}" y="9" text-anchor="middle" fill="#257de0" font-weight="600">both motors report 2500</text>{ruler(24, "Follower elbow", 814, 3079, "48.7°")}{ruler(76, "Leader elbow", 995, 3200, "35.4°")}</svg>')
    return sec("Calibration: what it is for", "A", "tight") + f"""
    <p class="lead">Calibration is <b>not a position the arm must return to</b>. It is a <b>ruler</b>: it turns the raw number a motor reports into a joint angle that means the same on both arms.</p>
    <h2>Why a ruler is needed</h2>
    <p>A motor does not know its angle. It only reports a number from 0 to 4095. Each motor was mounted slightly differently, so the same number means a different angle on each arm. These are your two elbow joints:</p>
    {svg}
    <p class="cap">Blue bar: the range recorded when you moved the elbow to both ends. Values from your calibration files before you calibrated again on 22 December, converted the way LeRobot 0.7.0 does it.</p>
    <p>The arm can move anywhere, all day, and the ruler stays correct. Without it, the follower would copy the number 2500 and hold its elbow about 13 degrees away from yours.</p>
    <h2>What is saved during calibration</h2>
    <ul><li><b>The middle:</b> you hold every joint near its middle and press ENTER.</li><li><b>The ends:</b> you move each joint to both ends; the lowest and highest numbers are kept.</li></ul>
    <p>Both go into the memory of the motors and into a file on the laptop, so they stay when the power is off.</p>
    <h2>Which steps use it</h2>
    {table(["Step", "Uses calibration?", "With the wrong calibration"], [
        ["Teleoperate", chip("g", "Yes"), "The follower does not match the leader's pose"], ["Record", chip("g", "Yes"), "Wrong angles are saved in every demonstration"],
        ["Replay and run the policy", chip("g", "Yes"), "The arm goes to the wrong place, and may hit the table"], ["Share and train", chip("n", "Not directly"), "The policy learns whatever angles were recorded"]], [26, 20, 54])}
    <h2>When to calibrate</h2>
    {table(["Situation", "Calibrate?"], [
        ["You start a new session, or switch the power off and on", chip("g", "No, it is remembered")], ["You swap the two USB cables", chip("g", "No")],
        ["You replaced a motor or took a joint apart", chip("y", "Yes, that arm")], ["The follower no longer matches the leader's pose", chip("y", "Yes, after checking the cables")],
        ["You are in the middle of recording a dataset", chip("r", "Avoid it") + " old and new demonstrations would no longer agree"]], [52, 48])}
    {callout("The one risk: mixing up the arms", "If the follower is started as the leader, LeRobot notices different values and offers “Press ENTER to use provided calibration file”. ENTER would write the <b>leader's</b> ruler into the <b>follower's</b> motors. So from slice 3, before the first movement, <code>rp</code> compares the motors with both files. If they are mixed up, it stops and tells you to check the cables. It only reads; it never writes.", "y", "ruler")}</section>"""


def gpu():
    return sec("Training on a GPU you can swap", "A") + f"""
    <p class="lead">We start with Nebius, but nothing in the app knows that. The app asks a <b>GPU module</b> five simple questions, and the module deals with the provider.</p>
    <div class="plug"><div class="bx"><h4>{icon("app-window", 16)}The app</h4>Training plan and Train screens. Never mentions a provider in its code.</div><div class="ar">{icon("arrow-right", 14)}</div>
    <div class="bx hi"><h4>{icon("cloud", 16)}GPU module</h4><b>1.</b> What will it cost?<br><b>2.</b> Start this job<br><b>3.</b> How is it going?<br><b>4.</b> Stop and delete it<br><b>5.</b> How much credit is left?</div><div class="ar">{icon("arrow-right", 14)}</div>
    <div class="bx"><h4>{icon("plug", 16)}SkyPilot</h4>Free tool that translates these into each provider's own commands.</div><div class="ar">{icon("arrow-right", 14)}</div>
    <div class="bx"><h4>{icon("server", 16)}Provider</h4><span class="pv on">Nebius, now</span><span class="pv">RunPod</span><span class="pv">Lambda</span><span class="pv">Vast, AWS, Google…</span></div></div>
    <h2>Changing provider</h2>
    <div class="flow"><div>{icon("key", 19)}<b>1. Add its key</b>In .env, or a key file</div><div class="ar">{icon("arrow-right", 14)}</div><div class="hi">{icon("wrench", 19)}<b>2. Change one line</b><code>infra: runpod</code></div><div class="ar">{icon("arrow-right", 14)}</div>
    <div>{icon("timer", 19)}<b>3. Run the speed test</b>15 minutes, gives the real cost</div><div class="ar">{icon("arrow-right", 14)}</div><div>{icon("graduation-cap", 19)}<b>4. Train</b>Same plan, same button</div></div>
    {pre(TRAINYAML, "gpu/train.yaml: the training job as it is today", "cloud")}
    <p class="cap">The fixed limit <code>timeout 6h</code> is a placeholder. In slice 8 the progress check and a limit of twice the planned time replace it (section 6).</p>
    <h2 style="break-before:page">Providers side by side</h2>
    {table(["", "Nebius", "RunPod", "Lambda"], [
        ["L40S, per hour", "<b>$1.55</b>", "<b>$1.09</b>", "Not offered; A100 at $1.99"], ["H100, per hour", "$4.50", "$2.89", "$3.79"],
        ["Uses your credits", chip("g", "Yes"), chip("r", "No"), chip("r", "No")], ["Cheaper, interruptible machines", chip("g", "Yes"), chip("g", "Yes"), chip("r", "No")],
        ["Pause and continue later", chip("g", "Yes"), chip("r", "Delete only"), chip("r", "Delete only")], ["Switches itself off", chip("g", "Yes"), chip("g", "Yes, by deleting"), chip("g", "Yes, by deleting")]], [31, 21, 23, 25])}
    <p class="cap">Prices for one GPU from SkyPilot's public price list, 19 December 2026; they change. Machines differ in processor and memory, so the cheapest hour is not always the cheapest training run. “Pause” and “interruptible” are what SkyPilot supports.</p>
    <h2>What is tested</h2>
    <ul><li>The training file is accepted for Nebius, RunPod and Lambda by changing only the provider line.</li><li>The module reads prices from inside its own container.</li>
    <li><b>Not tested yet:</b> renting a real machine. That needs your key and your approval, in slice 8.</li></ul>
    {callout("Why the GPU module has its own container", "SkyPilot and LeRobot need different versions of the same helper library, so they cannot be installed together. Two containers solve this. It also keeps your provider keys away from the part that controls the arms.", "n", "container")}</section>"""


TRAINYAML = repo_file("gpu", "train.yaml")


def credits():
    return sec("Credits and expected spending", "A") + f"""
    <p class="lead">When you open the app, the first screen shows <b>what you have</b>, <b>what the task should cost</b> and <b>what would be left</b>. The same summary appears in the terminal with <code>rp status</code>.</p>
    <h2>Expected cost of “put the cube in the box”</h2>
    {table(["Step", "Time on an L40S", "Lowest", "Highest"], [
        ["Speed test", "15 minutes", "$0.39", "$0.39"], ["Training, 3 runs", "2 to 6 hours each", "$9.29", "$27.87"], ["Policy on a remote GPU, only if the laptop is too slow", "1 hour", "$1.55", "$1.55"],
        ["<b>Total</b>", "", "<b>about $11</b>", "<b>about $30</b>"]], [48, 24, 14, 14])}
    <p class="cap">At $1.5484 per hour, <b>before tax</b>. The app adds your tax rate, <code>TAX_PERCENT</code> in .env. <b>This is an estimate.</b> I assume three runs, because the first try rarely works best, and 2 to 6 hours per run until we measure it. One run alone is about $3 to $9. Recording, Hugging Face storage for public files, the live site and the simulator cost nothing.</p>
    <h2>The estimate gets better as we go</h2>
    <div class="flow"><div>{icon("search", 19)}<b>Before</b>A range, from the table above</div><div class="ar">{icon("arrow-right", 14)}</div><div class="hi">{icon("timer", 19)}<b>After the speed test</b>Steps ÷ measured speed × price</div><div class="ar">{icon("arrow-right", 14)}</div>
    <div>{icon("activity", 19)}<b>During training</b>Cost so far and time left, live</div><div class="ar">{icon("arrow-right", 14)}</div><div>{icon("save", 19)}<b>Afterwards</b>Real cost saved, used for the next estimate</div></div>
    <h2>How the app knows your credits</h2>
    {callout("Nebius does not give your balance to programs", "I checked its public interface: prices, estimates and usage reports are there, but not the remaining balance. It is only shown on the Nebius billing page. So the first time, <b>you type the balance in</b>, and the app subtracts what each run costs.", "y", "coins")}
    {table(["State on the Start screen", "Meaning"], [
        [chip("y", "Enter your balance"), "First start, or the number is more than 30 days old. A button opens the billing page."],
        [chip("g", "Credits are enough"), "Balance is above the highest estimate."],
        [chip("y", "Might run out"), "Balance is between the lowest and the highest estimate. You decide."],
        [chip("r", "Not enough"), "Balance is below the lowest estimate. The app does not start a paid run."]], [30, 70])}
    <p>Another provider may share the balance. The GPU module's fifth question covers both cases: it answers with a number, or with “ask the user”.</p>
    <h2>You decide before every paid run</h2>
    <p>There is <b>no spending limit</b>. Before every paid run, the <b>Training plan</b> screen shows the dataset, policy, steps, GPU, time, cost with tax, and your credits before and after. The GPU is rented only when you approve. In the terminal, <code>rp train</code> shows the same plan and waits for “yes”.</p>
    <h2>How a run is checked</h2>
    {table(["Check", "When", "What happens"], [
        ["<b>Is it moving forward?</b>", "Every 5 minutes", "The machine looks at the step count. No new step for 15 minutes means the program is frozen: training stops."],
        ["<b>Is it learning?</b>", "Every 10,000 steps", "A version is saved. You see its error and speed, and can continue or stop."],
        ["<b>Is the machine idle?</b>", "10 minutes without work", "The machine and its disk are deleted."],
        ["<b>Last resort</b>", "Twice the planned time", "Training stops, in case the first check itself fails. A 4-hour plan stops after 8 hours at the latest."],
        ["<b>Stop button</b>", "Any time", "On the Train screen, with the cost beside it."]], [25, 22, 53])}
    <p class="cap">Why the first check is needed: a frozen program still counts as “working” for SkyPilot, so the idle check alone would never delete the machine. The checks run on the rented machine, so they also work when your laptop is off. The 5 and 15 minutes are my starting values. Machines above $2 per hour are still refused, so you never get a dearer one than the plan shows.</p>
    {callout("If the credits reach zero", "If you joined Nebius with a promotional credit and no bank card, Nebius stops your machines when the balance runs out. The policy is saved to Hugging Face during training, so we would keep the last saved version.", "n", "info")}</section>"""


def cameras():
    return sec("Cameras: the phone now, the wrist later", "A") + f"""
    <p class="lead">The first policy sees the world through <b>one exterior camera, your phone</b>. The wrist camera already has a place in every screen, file and module, marked “not installed”.</p>
    <h2>From the phone to the policy</h2>
    <div class="flow"><div>{icon("smartphone", 19)}<b>Your phone</b>DroidCam app, in a fixed holder</div><div class="ar">{icon("arrow-right", 14)}</div><div>{icon("usb", 19)}<b>USB cable</b>Steadier than Wi-Fi, and charges the phone</div><div class="ar">{icon("arrow-right", 14)}</div>
    <div class="hi">{icon("video", 19)}<b>Virtual camera</b>Always <code>/dev/video20</code></div><div class="ar">{icon("arrow-right", 14)}</div><div>{icon("bot", 19)}<b>LeRobot</b>Sees a normal 640 × 480 camera</div></div>
    <p>Because the phone ends up as a normal Linux camera, replacing it with a USB webcam later means changing one line in the profile.</p>
    {table(["Way to connect the phone", "State on your laptop", "Verdict"], [
        ["<b>DroidCam</b>", "Its computer program and the camera driver are already installed", chip("g", "Start with this")],
        ["<b>scrcpy</b>", "Not installed. Ubuntu's version is too old for camera use; the newest comes from its website. Needs Android 12 or later", chip("n", "Plan B")],
        ["<b>Built-in “webcam” USB option</b>", "The simplest, if your phone has it. Reports from March 2026 mention only the Galaxy S26 for Samsung", chip("n", "Look in USB settings")]], [26, 52, 22])}
    <h2>Rules that make recordings useful</h2>
    <ul><li><b>Never move the phone</b> between recording and running. Mark its place with tape.</li><li><b>Lock focus and brightness</b>, so the picture does not change by itself.</li>
    <li><b>Whole scene in view:</b> cube, box and gripper, all the time.</li><li><b>Do not disturb:</b> on, with the screen set to stay awake.</li></ul>
    <h2>What the design already does for the wrist camera</h2>
    {table(["Where", "Today", "When you add it"], [
        ["Profile file", "<code>wrist: null</code>", "One line with its device"], ["Devices screen", "Empty place, “not installed”", "Fills with a live picture and checks"], ["Session screen", "Empty frame beside the exterior view", "Second picture"],
        ["Doctor", "Skips it, without a warning", "Same checks as the exterior camera"], ["Picture size", "640 × 480", "Also 640 × 480: ACT needs all cameras the same size"]], [24, 38, 38])}
    {callout("What adding it later costs", "A policy trained with one camera cannot use a second one. The wrist camera means <b>new recordings and a new training run</b>, about $3 to $9. Your first dataset stays useful for exterior-only policies.", "y", "camera")}
    <p><b>When to decide:</b> after the first 10 tries. If the arm reaches the cube but misses the grip, a wrist camera is the likely help. The options stay open: a 32 × 32 mm USB module, which has printable SO-100 mounts, or a RealSense D405, which also measures depth but costs much more.</p></section>"""


def arm_section():
    motor = [("1", "Base", "Turns the whole arm left and right"), ("2", "Shoulder", "Lifts the upper arm"), ("3", "Upper arm", "Bends the elbow"), ("4", "Forearm", "Bends the wrist up and down"), ("5", "Wrist", "Turns the gripper"), ("6", "Fixed jaw", "Opens and closes the moving jaw")]
    deg = lambda v: f"{v}°" if v else "not measured"
    model = ["-110° to 110°", "-190° to 10°", "-10° to 180°", "-95° to 95°", "-160° to 160°", "-10° to 100°"]
    return sec("The arm: motors, sensors and limits", "A", "tight") + f"""
    <p class="lead">Both arms are SO-100: printed parts, seven in the 3D model, and <b>six motors of the same type</b>. Five motors place the gripper, the sixth opens and closes it. The app will show this on the screen <b>Arm specs</b>, built in slice 12.</p>
    <div class="armfig"><div>{arm_apart()}</div>{table(["Motor", "Sits in", "What it moves"], [[f"<b>{n}</b>", p, w] for n, p, w in motor], [16, 28, 56])}</div>
    <p class="cap">Drawn in a browser from the 3D shapes the app will use, with the parts pulled apart. White: printed parts. Blue: motors.</p>
    <h2>Actuators: what makes it move</h2>
    {table(["Property", "Value", "What it means"], [
        ["Motor", "Feetech STS3215, the 7.4 V type", "A servo: motor, gears, sensor and a small computer in one case"],
        ["Force", "16.5 kg·cm at 6 V, 19.5 at 7.4 V", "The most it can hold before it stalls. Your supplies give 5 V, so expect a little less. For steady work the maker gives 4 kg·cm at 6 V"],
        ["Speed", "42 turns per minute at 6 V, without load", "A quarter turn in about 0.4 seconds. At 5 V a little slower"],
        ["Gears", "1 : 345 in the usual version", "To check on the label of your motors. In the SO-100 instructions the gears of the <b>leader</b> are taken out, so your hand can move it"]], [14, 33, 53])}
    <h2>Sensors: what it can feel</h2>
    {table(["Sensor", "Where", "What we use it for"], [
        ["Angle, magnetic, 4096 steps per turn", "In each motor", "The position of the joint, in steps of 0.09°. Used by every movement and recording"],
        ["Voltage", "In each motor", "Doctor check 6: is the power on?"],
        ["Speed, load, current, temperature", "In each motor", "Available, not used by <code>rp</code> yet. Load is an estimate of the effort, not a measured force"]], [34, 18, 48])}
    <p>The arm has <b>no touch sensor and no camera of its own</b>. It learns about the cube only through the exterior camera.</p>
    <h2 style="break-before:page">Limits: how far each joint can turn</h2>
    {table(["Joint", "3D model: range", "3D model: total", "Your leader", "Your follower"], [
        [f"<b>{i}. {n}</b><br><small>{m}</small>", model[i - 1], f"{mo}°", deg(l), deg(f)] for i, (n, m, mo, l, f) in enumerate(LIMITS, 1)], [24, 22, 18, 18, 18])}
    <p class="cap">Model: MuJoCo Menagerie, which calls its limits approximate. Your arms: the total between the two ends you reached in the calibration of 22 December 2026, converted the way LeRobot 0.7.0 does it. The model and LeRobot put 0° in different places, so only the totals can be compared.</p>
    <h2>What these numbers say</h2>
    <ul><li><b>The base of your leader turns less than the base of your follower:</b> 182° against 258°. LeRobot counts from the middle of each range, so in teleoperation the follower gets at most 91° to each side. That is enough for a cube in front of the arm. The leader may simply not have been moved to both ends during calibration.</li>
    <li><b>The shoulder of your leader turns more than the follower's:</b> 243° against 209°. At the ends the follower stops while the leader still moves.</li>
    <li><b>The wrist turn has no measured limit.</b> LeRobot saves a full turn for this joint and does not ask you to move it to its ends. The cable is then what limits it, so do not turn it round and round.</li></ul>
    {table(["Three limits that are easy to mix up", "Where it is kept", "What it does"], [
        ["<b>Joint limit</b>, measured", "In the calibration file and in the motor", "The motor refuses to go past the ends you recorded"],
        ["<b>Joint limit</b>, 3D model", "In the model file", "Used by the simulator. It does not protect the real arm"],
        ["<b>Step limit</b>, 10°", "In the profile, <code>max_step_degrees</code>", "How far ahead of the arm its next goal may be. It limits speed and force, not the range"]], [34, 30, 36])}
    {callout("Limits do not know about the table", "Every joint can be inside its limits while the gripper hits the table or the arm hits itself. Keep a hand near the power switch, as before.", "y", "hand")}</section>"""


MODULES = [
    ("id-card", "Registry", "What is plugged in?", "The address book of so100-fc. Finds each arm by its adapter's serial number, looks up its current port, and remembers its role.",
     ("usb", "USB devices"), ("bot", "so100-fc, ready to use"), "Devices", "1 and 5"),
    ("pencil-ruler", "Arm specs", "What is my arm made of?", "Knows the parts, motors, sensors and joint limits of an SO-100, and compares them with the calibration of each arm.",
     ("ruler", "Spec + calibration"), ("box", "3D view + limits"), "Arm specs", "12"),
    ("stethoscope", "Doctor", "Where does it break?", "Tests the chain from cable to movement, stops at the first problem and says how to fix it.",
     ("cable", "An arm or camera"), ("list-checks", "Result + next step"), "Doctor log", "2"),
    ("joystick", "Session", "Make it move and record", "Starts teleoperation, recording and replay with your saved settings.",
     ("hand", "Your movements"), ("video", "Demonstrations"), "Session", "3 and 6"),
    ("upload", "Hub", "Keep it and share it", "Sends datasets and policies to Hugging Face and brings them back.",
     ("database", "Local dataset"), ("globe", "Online dataset"), "Data", "7"),
    ("cloud", "GPU", "Rent a GPU, then stop it", "Rents a machine from any supported provider, trains, checks its progress, and always switches it off.",
     ("database", "Dataset"), ("brain", "Trained policy"), "Training plan, Train", "8"),
    ("satellite-dish", "Remote", "Think far away, move here", "The policy thinks on a rented GPU while the laptop keeps control of the motors.",
     ("camera", "Camera + joints"), ("move-3d", "Next moves"), "Session", "9"),
    ("box", "Sim", "Try it without risk", "A 3D twin of so100-fc that copies, replays or tests a policy.",
     ("activity", "Joint angles"), ("rotate-3d", "3D twin"), "Sim", "10"),
    ("app-window", "Web app", "See and control it all", "The screens you click. It only shows what the other modules do; it has no robot logic of its own.",
     ("layers", "All modules"), ("monitor", "Screens"), "All", "4 onwards"),
    ("coins", "Budget", "Can I afford it?", "Keeps your credit balance, writes the plan for each run and records what it really cost.",
     ("cpu", "GPU price and time"), ("dollar-sign", "Estimate, spent, left"), "Start, Training plan", "0 and 8"),
    ("globe", "Live site", "Show it to the world", "Publishes a safe demo of the app on GitHub Pages. No keys, no real arms.",
     ("app-window", "Web app"), ("globe", "Public page"), "Live site", "11"),
]


def modules():
    cards = "".join(f"""<div class="mod"><div class="mh"><div class="badge">{icon(ic, 23)}</div><div><h3>{n}</h3><div class="q">{q}</div></div></div><p>{d}</p>
        <div class="io"><div>{icon(a[0], 17)}{a[1]}</div><div class="ar">{icon("arrow-right", 13)}</div><div class="me">{icon(ic, 17)}{n}</div><div class="ar">{icon("arrow-right", 13)}</div><div>{icon(b[0], 17)}{b[1]}</div></div>
        <div class="ft">{tag("Screen: " + s)}{tag("Built in slice " + sl)}</div></div>""" for ic, n, q, d, a, b, s, sl in MODULES)
    pl = lambda i, t: f'<div class="pl">{icon(i, 13)}{t}</div>'
    arch = f"""<div class="arch"><div class="place"><h3>{icon("container", 16)}Your laptop</h3><small>In Docker, next to the arms. The GPU module has its own container</small>
        {pl("app-window", "Web app + Sim")}{pl("id-card", "Registry + Doctor")}{pl("joystick", "Session")}{pl("coins", "Budget")}{pl("cloud", "GPU module")}</div>
        <div class="flowcol"><div>recordings{RIGHT}</div><div>trained policy{LEFT}</div></div>
        <div class="place"><h3>{icon("globe", 16)}Hugging Face</h3><small>The shared shelf. Free for public files</small>{pl("database", "Datasets")}{pl("brain", "Policies")}{pl("activity", "Training charts")}</div>
        <div class="flowcol"><div>recordings{RIGHT}</div><div>trained policy{LEFT}</div></div>
        <div class="place"><h3>{icon("cloud", 16)}GPU provider</h3><small>Nebius first. On only when needed</small>{pl("graduation-cap", "Training")}{pl("satellite-dish", "Remote policy")}</div></div>
        <div class="live">{icon("activity", 16)}<span><b>Live control, only while a remote policy runs:</b> the laptop sends camera images and joints to the GPU and gets the next moves back, over Zenoh.</span></div>"""
    return sec("The modules, one picture each", "A") + f"""<p>Each card reads from left to right: what goes in, the module, and what comes out.</p><div class="mods">{cards}</div></section>
    <section style="break-before:auto"><h2>Where the modules live</h2>{arch}<div class="live">{icon("globe", 16)}<span><b>Live site on GitHub Pages:</b> reads public datasets and charts from Hugging Face. It has no connection to your laptop.</span></div>
    <p class="cap">Files never travel directly between the laptop and the GPU. They always pass through Hugging Face, so there is one place to look.</p>
    <h2 style="break-before:page">One profile file describes so100-fc</h2>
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
  exterior: { source: phone, device: /dev/video20, width: 640, height: 480, fps: 30 }
  wrist: null                          # empty place, ready for later
task:
  name: cube_in_box
  instruction: "Put the cube in the box"
  dataset: cuycorp/so100_cube_in_box   # public''', "profiles/so100-fc.yaml", "id-card")}
    <p class="cap">Both arms can use the calibration name so100-fc because LeRobot keeps leader and follower files in separate folders.</p></section>"""


DEC = [
    ("How to talk to the arms", [("SO-100 now", 25), ("Shows failures", 20), ("Remembers", 20), ("You learn", 15), ("Low effort", 10), ("Support", 10)],
     [("RobotPlayground on LeRobot", [5, 5, 5, 5, 2, 3], "We own the profile and the checks; LeRobot moves the arms."),
      ("LeRobot commands alone", [5, 4, 1, 4, 3, 5], "Reliable, but you retype ports and names every time."),
      ("phosphobot", [4, 2, 4, 2, 4, 3], "Polished, but a separate system with its own ideas."),
      ("LeLab", [3, 1, 3, 2, 4, 4], "Saves port names that change. See the diagnosis.")]),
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
     [("MuJoCo (chosen)", [5, 5, 5, 4, 4], "Runs on the processor and in the browser. An SO-ARM100 model exists."),
      ("URDF Studio", [4, 4, 3, 4, 3], "Good for editing scenes. Optional later."),
      ("PyBullet", [4, 4, 2, 2, 4], "Works, but has less current robot-learning material."),
      ("Genesis", [2, 3, 3, 4, 3], "Slow without a GPU."),
      ("Isaac Sim", [1, 4, 3, 5, 1], "Needs a strong NVIDIA card. Not possible here.")]),
]


NOTE = {"Where to train": '<p class="cap">The H100 scores highest because it can also train large policies. ACT is small, so we start on the cheaper L40S.</p>'}


def compare():
    web = [("Time to build", 20), ("Ease of use", 20), ("Easy updates", 15), ("USB access", 10), ("Video + 3D", 10), ("Your skills", 10), ("Fits Docker", 10), ("Other devices", 5)]
    opt = [("Web app (chosen)", [5, 4, 5, 4, 4, 5, 5, 5], "One codebase for the laptop and the live site."), ("Electron desktop app", [3, 5, 3, 4, 5, 4, 2, 1], "Installers and updates to maintain."),
           ("Tauri desktop app", [3, 5, 3, 4, 3, 4, 2, 1], "Smaller, but adds Rust."), ("Qt desktop app", [2, 4, 2, 5, 4, 2, 2, 1], "Every screen built from scratch.")]
    lay = [("Change provider", 30), ("Stops itself", 20), ("Low effort", 20), ("You learn", 15), ("Light", 15)]
    lop = [("SkyPilot (chosen)", [5, 5, 4, 3, 2], "Many providers and automatic shutdown. Needs its own container."), ("Own plug-ins", [3, 3, 2, 5, 5], "Teaches more, but each provider is new code."),
           ("Hugging Face Jobs", [1, 5, 5, 2, 5], "Simplest, but one provider, and not your credits.")]
    out = sec("The comparisons behind the choices", "A") + "<p>Ratings from 1 (poor) to 5 (excellent), darker is better. The score is the weighted average, out of 100. The ratings are my judgement for your situation.</p>"
    for t, c, o in [("App type", web, opt), ("GPU layer", lay, lop)] + DEC:
        out += f'<div class="keep"><h2>{t}</h2>{scored(c, o)}{NOTE.get(t, "")}</div>'
    return out + "</section>"


def screens():
    out = sec("The app, screen by screen", "A") + f"""
    <p class="lead">Nine tabs, plus the public live site. On each screen, plain words come first and technical codes come last, as small tags.</p>
    <h2>Three colours, with one meaning everywhere</h2>
    <div class="leg3"><div class="g"><b>{icon("circle-check", 17, "#0a7d1c")}Green: running or ready</b>It works. For the GPU: a machine is on, and costs money.</div>
    <div class="r"><b>{icon("circle-x", 17, "#b3261e")}Red: not running</b>It is off, not connected, or it failed. The text beside it says which.</div>
    <div class="y"><b>{icon("hand", 17, "#7a5200")}Yellow: needs a step from you</b>Something only you can do, such as adding a key or switching on the power.</div></div>
    <p>Grey means “for information” or “waiting for an earlier step”. Every colour comes with an icon and a word, so the meaning never depends on colour alone.</p>
    <h2>The same status in different situations</h2>
    {table(["Item", "Green", "Red", "Yellow: your step"], [
        ["<b>GPU</b><br><small>rented, now from Nebius</small>", chip("g", "Running · $1.55/h"), chip("r", "Not running · $0/h"), chip("y", "Add key file")],
        ["<b>Credits</b><br><small>your money at the provider</small>", chip("g", "Enough"), chip("r", "Not enough"), chip("y", "Enter balance")],
        ["<b>Hugging Face</b><br><small>where files are kept</small>", chip("g", "Connected"), chip("r", "Cannot be reached"), chip("y", "Add token")],
        ["<b>Arm: board</b><br><small>the adapter, from slice 1</small>", chip("g", "Found"), chip("r", "Not found"), chip("y", "Assign a role")],
        ["<b>Arm: motors</b><br><small>six per arm, from slice 2</small>", chip("g", "6 of 6 answer"), chip("r", "Motor missing"), chip("y", "Switch on power")],
        ["<b>Camera</b><br><small>what the policy sees</small>", chip("g", "Live"), chip("r", "Not connected"), chip("y", "Pick a role")],
        ["<b>Arm: calibration</b><br><small>the right ruler, from slice 3</small>", chip("g", "Matches"), chip("r", "Belongs to the other arm"), chip("y", "Calibrate now")]], [25, 25, 25, 25])}
    <p>An arm is called <b>Ready</b> only when its board, motors and calibration are all green. A plugged-in cable alone proves little. A layer we cannot test yet is grey, “Not checked yet”.</p>
    <h2>What every screen has in common</h2>
    <ul><li><b>Top bar:</b> the robot's name and the state of the arms, Hugging Face, the GPU and your credits, always visible.</li><li><b>Boards:</b> a name, one line saying what it is for, then labelled rows.</li>
    <li><b>Next step:</b> if you must do something, it is written in a yellow box with a button.</li></ul>
    <p class="cap">The next ten pages are design drawings with example data, not photos of a finished app.</p></section>"""
    for i, (name, q, fn, notes) in enumerate(SCREENS, 1):
        out += (f'<section class="wide"><h1>Screen {i} of {len(SCREENS)}: {name}</h1><p class="lead">{q}</p>{fn()}'
                f'<div class="notes">{"".join(f"<div>{n}</div>" for n in notes)}</div></section>')
    return out


# ================================================================== PART B
TESTED = [
    ["The app container builds, with LeRobot 0.7.0 and all its commands", chip("g", "Passed")],
    ["The app container reads a picture from a camera (the laptop webcam)", chip("g", "Passed")],
    ["Both calibration files open, with 6 joints each", chip("g", "Passed")],
    ["The GPU container builds and reads live prices", chip("g", "Passed")],
    ["compose.yaml is valid", chip("g", "Passed")],
    ["The training file is accepted for Nebius, RunPod and Lambda", chip("g", "Passed")],
    ["The setup steps of the training file work on Ubuntu 22.04 and 24.04", chip("g", "Passed")],
    ["A 2-step ACT training runs in the app container, on a public SO-100 dataset", chip("g", "Passed")],
    ["Slice 0: <code>rp status</code> shows credits, costs and missing keys; its 12 tests pass", chip("g", "Passed")],
    ["The container opens the arms' serial ports", chip("g", "Passed, slice 2")],
    ["The motors still hold the values of the calibration files", chip("g", "Passed, slice 3")],
    ["The phone works as a camera", chip("g", "Passed, slice 5")],
    ["The real SO-100 parts can be drawn apart in a browser, from plain files", chip("g", "Passed, 30 December")],
    ["Nebius login, renting and automatic switch-off", chip("y", "Slice 8, key needed")]]
DOCKERFILE, GPUDOCKER = repo_file("Dockerfile"), repo_file("gpu", "Dockerfile")
COMPOSE, ENV = repo_file("compose.yaml"), repo_file(".env.example")


def setup():
    return sec("The base: Docker and the .env file", "B") + f"""
    <p class="lead">Two containers: <b>app</b> for the arms and screens, <b>gpu</b> for renting machines. Both exist and run. The files below are the ones in your project today. The <code>.env</code> file keeps your keys in one place, outside the code.</p>
    <h2>Which file does what</h2>
    {table(["File", "What it holds", "Saved in Git?"], [
        [code("Dockerfile"), "Recipe for the app: Python, LeRobot 0.7.0, tools", chip("g", "Yes")], [code("gpu/Dockerfile"), "Recipe for the GPU module: SkyPilot", chip("g", "Yes")],
        [code("gpu/train.yaml"), "The training job and the provider line", chip("g", "Yes")], [code("compose.yaml"), "How to start both, and which devices they may use", chip("g", "Yes")],
        [code("profiles/so100-fc.yaml"), "Your robot, cameras and task", chip("g", "Yes")], [code(".env.example"), "The list of keys, with no values", chip("g", "Yes")],
        [code(".env"), "<b>Your real keys</b>", chip("r", "Never")], [code("~/.nebius/credentials.json"), "<b>The Nebius key file</b>, outside the repository", chip("r", "Never")]], [32, 50, 18])}
    {pre(ENV, ".env.example", "key")}
    <h2>Keys you need to provide</h2>
    {table(["Key", "Needed from", "What you see until then", "Where to get it"], [
        ["Phone permission", "Slice 5", chip("y", "Allow on phone"), "Phone settings: Developer options, USB debugging"],
        ["Hugging Face token", "Slice 7", chip("y", "Add token"), "huggingface.co, Settings, Access Tokens, type “write”"],
        ["Nebius key file and tenant ID", "Slice 8", chip("y", "Add key file"), "Nebius console. Created for a “service account” (a user for programs)"]], [24, 14, 22, 40])}
    {pre(DOCKERFILE, "Dockerfile", "container")}{pre(GPUDOCKER, "gpu/Dockerfile", "cloud")}{pre(COMPOSE, "compose.yaml", "layers")}
    <h2 style="break-before:page">What has been tested on your laptop</h2>
    {table(["Test", "Result"], TESTED, [66, 34])}
    <p class="cap">166 and 81 are how Linux labels serial adapters and cameras. Without those two lines a container can see the devices but may not open them.</p></section>"""


def decide():
    return sec("Your decisions", "B") + f"""
    <h2 style="margin-top:0">Settled</h2>
    {table(["Question", "Your answer"], [
        ["Arms", "Both are SO-100"], ["First task", "Put the cube in the box"], ["Dataset", "Public"], ["App type", "Web app, with a public showcase on GitHub Pages"],
        ["GPU", "Start with Nebius, through SkyPilot so it can be changed"], ["Credits", "Shown at start, with the expected spending"], ["Specification of the arm", "Its own screen: motors, sensors, joint limits and a 3D view with the parts apart"], ["Spending limit", "None. You read a training plan and decide before every paid run"], ["Training plan", "Its own tab, between Data and Train"],
        ["Stopping a run", "By checking its progress. Last resort: twice the time in its training plan"], ["Before the first movement", "<code>rp</code> checks that each arm has its own calibration"], ["Finding an arm", "By the serial number of its adapter. You assign each role once"], ["Checking an arm", "One layer per slice: board, then motors, then calibration"],
        ["USB socket as plan B", "Dropped. Both adapters have a serial number"], ["Power, phone stand, USB", "5 V supplies, a stand, and 4 free sockets"], ["Camera", "Phone as exterior camera; the wrist camera has an empty place"],
        ["LeRobot, policy, charts, simulator", "0.7.0, ACT, Trackio, MuJoCo in the browser"]], [34, 66])}
    <h2>Still open</h2>
    {table(["Question", "Needed before", "My suggestion"], [
        ["What is your Nebius balance?", "Slice 8", "Read it on the billing page and type it into the Start screen"],
        ["Which wrist camera, if any?", "After the first 10 tries", "Only if the arm reaches the cube but misses the grip"]], [40, 20, 40])}
    {callout("To start", "Slices 0 to 6 work. Slice 12 needs no arms and no account; slice 7 needs a Hugging Face token.", "y", "flag")}
    <h2>Sources</h2><p class="cap">LeRobot 0.5.2 and 0.7.0, LeLab 0.1.0 and SkyPilot 0.15.0 source code. LeRobot remote inference: huggingface.co/docs/lerobot/en/remote_inference. Versions: pypi.org and registry.npmjs.org, 19 December 2026.
    Nebius prices, credits, budgets and public interface: docs.nebius.com (compute/resources/pricing, signup-billing, cli/reference/billing) and github.com/nebius/api. GitHub Pages: docs.github.com/pages. Chrome and local programs: Chrome “Local Network Access” articles, 2025 to 2026.
    MuJoCo browser version: npmjs.com/package/@mujoco/mujoco. Arm model: github.com/google-deepmind/mujoco_menagerie. Wrist camera mounts: github.com/TheRobotStudio/SO-ARM100. Phone as camera: droidcam.app, github.com/Genymobile/scrcpy, androidcentral.com (Galaxy S26 webcam).
    Motor values: Feetech STS3215 product specification A/0 (10 April 2020) and github.com/TheRobotStudio/SO-ARM100. Laptop facts: kernel log, USB list and processor timing tests from 29 November to 19 December 2026. Icons: Lucide (ISC licence).</p></section>"""


SL = [("container", "Base", 0), ("usb", "See the arms", 1), ("settings", "Talk to motors", 1), ("joystick", "First move", 1), ("app-window", "First screens", 1), ("camera", "Camera", 0),
      ("circle-dot", "Record", 1), ("upload", "Share", 0), ("graduation-cap", "Train", 0), ("brain", "Run policy", 1), ("box", "Sim twin", 1), ("globe", "Live site", 0), ("pencil-ruler", "Arm specs", 0)]


def overview():
    tr = "".join(f'<div class="{"arm" if a else ""}">{icon(i, 17)}<em>{n}</em>{t}</div>' for n, (i, t, a) in enumerate(SL))
    return sec("How we work: one slice at a time", "B") + f"""
    <p class="lead">A slice is a thin piece that works from end to end. Each one finishes with something you can see move, read or click. We do it together with the arms connected, and only start the next slice when this one passes.</p>
    <div class="track">{tr}</div><p class="cap">Blue: needs the arms connected. Slices 10, 11 and 12 can start any time after slice 4. Slice 12 is best done before slice 10, because both use the same 3D shapes. It has number 12 so that the other slices keep theirs.</p>
    {table(["Step", "Who", "What happens"], [
        ["1. Build", "Claude, with you", "The smallest code for this slice. You write the part marked “your decision”."],
        ["2. Plug in", "You", "You connect the arms and say what you see: lights, sounds, movement."],
        ["3. Run", "Together", "We run one command and compare the result with “you should see”."],
        ["4. Fix", "Together", "If it differs, we use the “if it fails” table and change one thing at a time."],
        ["5. Keep", "Claude", "The cause and fix become a new check in the Doctor, so it is caught next time."]], [15, 20, 65])}
    {callout("Before any slice that moves the arm", "Clear the table around the follower. Keep one hand near its power switch. Switching off the power makes the arm drop, so support it or keep it low.", "y", "hand")}
    {table(["Slice", "Result you can see", "Module", "Screen"], [
        ["0 Base", "One command shows credits, expected cost and missing keys", "Budget", "none"], ["1 See the arms", "Both boards found and listed by role, whatever port they use", "Registry", "none"],
        ["2 Talk to motors", "“6 of 6 motors answer” for each arm", "Doctor", "none"], ["3 First move", "Calibration checked, then the follower copies the leader", "Doctor, Session", "none"],
        ["4 First screens", "The same checks in the browser", "Web app", "Start, Devices, Doctor log"], ["5 Camera", "Live picture from your phone", "Registry, Doctor", "Devices"],
        ["6 Record", "5 demonstrations, replayed by the arm", "Session", "Session"], ["7 Share", "Your dataset opens online", "Hub", "Data"],
        ["8 Train", "A trained policy, and the GPU switched off", "GPU, Budget", "Training plan, Train"], ["9 Run policy", "The arm does the task alone", "Remote", "Session"], ["10 Sim twin", "A 3D arm copies the real one", "Sim", "Sim"], ["11 Live site", "Your page opens on any phone or computer", "Live site", "Live site"], ["12 Arm specs", "The arm in 3D, its parts apart, with the limits of each joint", "Arm specs", "Arm specs"]], [19, 45, 18, 18])}</section>"""


def slice_(n, name, goal, build, you, see, fails, cmd=None, yours=None, arms=True):
    li = lambda xs, t="ul": f"<{t}>" + "".join(f"<li>{x}</li>" for x in xs) + f"</{t}>"
    ic = SL[n][0]
    a = tag("Arms connected") if arms else tag("No arms needed")
    y = f'<div class="yours">{icon("hand", 12)} <b>Your decision:</b> {yours}</div>' if yours else ""
    return f"""<div class="slice"><div class="sh"><div class="sn">{n}</div>{icon(ic, 22, "#257de0")}<div><h3>{name}</h3><small>{goal}</small></div><span class="sp"></span>{a}</div><div class="sb">
      <div class="duo"><div><h4>{icon("wrench", 12)}We build</h4>{li(build)}</div><div><h4>{icon("hand", 12)}You do</h4>{li(you, "ol")}</div></div>
      {pre(cmd) if cmd else ""}<h4>{icon("eye", 12)}You should see</h4><ul><li>{see}</li></ul>
      <h4>{icon("stethoscope", 12)}If it fails</h4>{table(["What you see", "Likely cause", "What we try"], fails, [30, 30, 40])}{y}</div></div>"""


def slice0_intro():
    return f"""<h2>What slice 0 does</h2>
    <p>Slice 0 prepares your laptop. It does <b>nothing with the arms yet</b>, and it opens no website: you only use the terminal.
    At the end you have two Docker containers, which are closed boxes with their own programs inside, and one command that shows what is ready.</p>
    {diagrams.slice0()}
    <p class="cap">Blue numbers: the command that adds each part, in order. Arrows: where information goes. Dashed: the place is prepared, but a later slice uses it.</p>
    {table(["Command", "What it adds"], [
        ["<b>1</b> &nbsp;" + code("make setup"), "The file " + code(".env") + ", with your settings and empty places for your keys"],
        ["<b>2</b> &nbsp;" + code("make build"), "The two containers, " + code("app") + " and " + code("gpu") + ", with their programs installed"],
        ["<b>3</b> &nbsp;" + code("make prices"), "The file " + code("state/gpu.json") + ": the " + code("gpu") + " container looks up the price and writes it down"],
        ["<b>4</b> &nbsp;" + code("make balance USD=50"), "The file " + code("state/balance.json") + ", with your GPU credits"],
        ["<b>5</b> &nbsp;" + code("make status"), "Nothing new. The " + code("app") + " container reads the files and shows the result"]], [30, 70])}
    <p>A container opens when you run a command and closes when it ends. The files stay, so the next command can use them.</p>
    <p><b>Slice 0 is complete when</b> {code("make status")} shows LeRobot in green and a table of expected costs. Yellow lines about keys are fine, because later slices need them.</p>"""


def commands():
    app = "docker compose run --rm app "
    return f"""<div style="break-inside:avoid"><h2>The commands of slice 0</h2>
    <p>Type the short command in a terminal, in the {code("RobotPlayground")} folder. None of them moves an arm, rents a computer or costs money.</p>
    {table(["Short command", "What it does", "What it runs"], [
        [code("make"), "Lists the short commands", "The list is in " + code("Makefile")],
        [code("make setup"), "First time only: creates .env and the folder for the GPU key. Keeps a .env you already have", code("mkdir") + " and " + code("cp")],
        [code("make build"), "Builds the two boxes. Again only when the installed programs change", code("docker compose build")],
        [code("make prices"), "Looks up today's GPU price and saves it", code("docker compose run --rm gpu")],
        [code("make status"), "Shows what is ready, what is missing and the expected costs", code(app + "rp status")],
        [code("make balance USD=50"), "Saves your GPU credits, here $50, to compare them with the costs", code(app + "rp balance 50")],
        [code("make test"), "Runs the 12 automatic tests of the cost calculations", code(app + "pytest -q tests -p no:cacheprovider")]], [24, 38, 38])}
    <p class="cap">{code("docker compose run --rm app")} means: open the app box, run what follows, then close it. Your saved files stay. Commands such as {code("rp devices")}, {code("rp doctor")} and {code("rp teleop")} came with later slices; <code>make</code> lists them all.</p></div>"""


def slices():
    c = code
    return sec("The slices", "B") + "<p>Each slice adds its own <code>rp</code> commands. Slices 0 to 6 are built. <code>make</code> lists the commands that exist today.</p>" + slice0_intro() + "".join([
        slice_(0, "Base", "Both containers start, and you see your credits, the expected cost and the missing keys", ["The files from section 14", "The Budget module, and two commands: " + c("rp status") + " and " + c("rp balance"), "<b>State: built and working.</b> Still to remove: the old “Limit per run” line"],
               ["Create .env with " + c("make setup") + " and leave the keys empty for now", "Build the boxes, then read the GPU price", "Save your Nebius balance with " + c("make balance") + ", if you know it", "Run " + c("make status")], "LeRobot 0.7.0 in green, and the expected cost of the cube task: about $13 to $36 with 20% tax. The GPU key is yellow until slice 8. Hugging Face is green if you logged in on this laptop before, otherwise yellow. Credits are red if the balance you saved is too low for the task.",
               [["“Permission denied” on Docker", "Docker is not running", c("systemctl status docker")], ["Files in the cache cannot be written", "User number differs from 1000", "Compare " + c("id -u") + " with the Dockerfile"], ["No cost table", "The GPU price has not been read yet", c("make prices")]],
               "make setup            # create .env\nmake build            # build the two boxes\nmake prices           # read the GPU price\nmake balance USD=50   # optional: your real balance instead of 50\nmake status           # the result", arms=False) + commands(),
        slice_(1, "See the arms", "Know which arm is which, whatever port they get", ["The Registry: list the adapters by serial number", c("--assign") + ": saves a role to so100-fc.yaml, once"],
               ["Plug in <b>only the leader</b> and assign its role", "Plug in the follower too and assign its role", "Swap the two USB cables and run " + c("rp devices") + " again"],
               "Each arm keeps its role, even when the port name changes. For each arm: board <b>Found</b> in green; motors and calibration <b>Not checked yet</b> in grey.",
               [["No adapter listed", "Charge-only cable, or a bad USB port", "Another cable, then another port; watch " + c("journalctl -kf")], ["Listed outside Docker, not inside", "The /dev line is missing in compose.yaml", "Check the volumes section"],
                ["“Operation not permitted”", "The 166 rule is missing", "Check device_cgroup_rules"], ["“More than one adapter without a role”", "Both arms were plugged in before the first role was saved", "Unplug one arm and assign again"], ["Your phone appears as an arm", "Phones also look like serial ports", "We only accept adapters with USB ID 1a86:55d3"]],
               "ls -l /dev/serial/by-id/                 # what Linux sees\ndocker compose run --rm app rp devices --assign leader     # only the leader is plugged in\ndocker compose run --rm app rp devices --assign follower   # now both are\ndocker compose run --rm app rp devices                     # what we make of it"),
        slice_(2, "Talk to the motors", "Every joint answers, with a healthy voltage", ["The Doctor: checks 1 to 6 of the chain", "Evidence and a next step for each check"],
               ["Close LeLab and phosphobot", "Switch on both power supplies", "Run the check; then unplug one motor cable on purpose and run it again"],
               "6 of 6 motors on each SO-100. With the cable out, the Doctor names the first motor that is missing.",
               [["0 of 6 answer", "No power, or the first cable is loose", "Check the power supply, then the cable to motor 1"], ["Only 1 to 3 answer", "Cable between motors 3 and 4", "Reseat that cable, with the power off"],
                ["“Port busy”", "Another program holds the arm", c("fuser -v /dev/ttyACM*") + " names it"], ["Answers come and go", "Weak supply or worn cable", "Read the voltage while the arm moves"]],
               "docker compose run --rm app rp doctor",
               "write the 5 to 10 lines that turn “which motors answered + voltage” into one clear message. You choose what counts as a warning and what as a failure."),
        slice_(3, "First move", "The follower copies the leader, with nothing to type in", ["Calibration copied to the name so100-fc (originals stay)", "Doctor check 7: do the motors match the file of this arm? It only reads", "The Session module: " + c("rp teleop") + ", which starts only if check 7 passes"],
               ["Put both arms in a similar, relaxed pose", "Run for 10 seconds, one hand at the power switch", "Move one joint at a time"],
               "Calibration <b>Matches</b> for both arms. Then the follower mirrors every joint smoothly. Unplug, replug in another order, and it starts again in under 30 seconds.",
               [["“Belongs to the other arm”", "The motor cables or the roles are mixed up", "Check the cables, then the roles. Do not press ENTER if LeRobot offers a calibration file"], ["Matches neither file", "The arm was calibrated with another program", "Calibrate that arm again"],
                ["The arm jumps at the start", "The arms started in different poses", "Stop, match the poses, lower the speed limit"], ["One joint is offset", "That calibration is old", "Calibrate that arm again (6 joints)"],
                ["“Incorrect status packet”", "A short communication error", "LeRobot 0.7 retries by itself; if it repeats, check cables"], ["Movement is late", "Camera or display slows the loop", "Try without camera first"]],
               "cd ~/.cache/huggingface/lerobot/calibration\ncp -n robots/so_follower/*_follower.json      robots/so_follower/so100-fc.json\ncp -n teleoperators/so_leader/*_leader.json  teleoperators/so_leader/so100-fc.json\ndocker compose run --rm app rp teleop --seconds 10",
               "how far a joint may move in one step. Small is safe but slow to follow; large is quick but can hit the table."),
        slice_(4, "First screens", "The checks you trust, now in the browser", ["FastAPI serving the Registry and Doctor results", "The Start, Devices and Doctor log screens in React"],
               ["Open the app with both arms ready", "Unplug the follower and watch", "Plug it back in"], "The follower's board turns red within about 2 seconds and green again after the replug. The Doctor log shows the same text as the terminal.",
               [["The page does not open", "Port 8000 is taken", c("ss -ltnp | grep 8000")], ["The board does not change", "Live updates are not arriving", "Compare with " + c("rp devices") + "; same result means the screen is at fault"]],
               "docker compose up        # then open http://localhost:8000",
               "in which order boards appear, and what each yellow message tells you to do."),
        slice_(5, "Camera", "A steady picture from your phone, always under the same name", ["The phone as virtual camera /dev/video20, started by one command", "A camera check in the Doctor; an empty place for the wrist camera"],
               ["Install DroidCam on the phone and allow USB debugging", "Fix the phone so it sees cube, box and gripper", "Lock focus and brightness; mark the position with tape"], "A live 640 × 480 picture at 30 frames per second, named “exterior”. Unplug the cable and it turns red.",
               [["“unauthorized”", "The phone has not accepted this laptop", "Unlock the phone and accept the message"], ["/dev/video20 is missing", "The virtual camera driver is not loaded", "Run the first command again"], ["Black picture", "DroidCam is closed or the phone is locked", "Open the app, keep the screen awake"],
                ["Picture arrives late", "Wi-Fi, or the phone is hot", "Use the cable; film a clock to measure the delay"], ["Still not good enough", "This phone and DroidCam do not match", "Plan B: scrcpy. Plan C: the laptop webcam"]],
               "sudo modprobe v4l2loopback video_nr=20 card_label=so100-fc-exterior exclusive_caps=1\ndroidcam-cli -dev=/dev/video20 -size=640x480 adb 4747\ndocker compose run --rm app rp doctor --camera exterior",
               "where the phone stands. From the side shows height better; from above shows position better.", arms=False),
        slice_(6, "Record", "Five good demonstrations, replayed by the arm", ["Record and replay in the Session module", "The Session screen with joint bars"],
               ["Put one cube and one box on the table, mark the box with tape", "Record 5 short demonstrations", "Replay one with the cube in the same place"], "The arm repeats your movement and roughly moves the cube. No missing frames.",
               [["Pauses between episodes", "Video is being compressed", "Normal; if long, try a lighter video format"], ["The dataset name has a date added", "LeRobot 0.7 does this by default", "Keep it, or set " + c("no_stamp")], ["Replay misses the cube", "Cube or base moved", "Mark both positions with tape"]],
               "docker compose run --rm app rp record --task \"Put the cube in the box\" --episodes 5",
               "how much the cube's start position varies. Always the same place is easy to learn; a small area teaches more, but needs more demonstrations."),
        slice_(7, "Share", "Your dataset is safe online", ["The Hub module: upload, download, dataset description", "The Data screen"],
               ["Create a “write” token and put it in .env", "Check the videos: nothing private in view, because the dataset is public", "Record up to 50 episodes, remove bad ones"], "Hugging Face turns from yellow to green, and the dataset opens in the online viewer.",
               [["“401 Unauthorized”", "Token missing, expired or read-only", "New token with write access, restart the app"], ["Upload stops halfway", "Network", "Run it again; finished files are skipped"]],
               "docker compose run --rm app rp push so100_cube_in_box", "what makes an episode bad enough to delete.", arms=False),
        slice_(8, "Train", "A trained policy, a known cost, and a machine that is gone again", ["The GPU module with its five questions, Nebius first", "The speed test, the progress check and the last-resort time limit, both on the rented machine", "The Training plan and Train screens"],
               ["Create the Nebius service account and key file", "Type in your balance", "Read and approve the plan of the speed test, then of the full run"], "The speed test turns “$3 to $9” into one number. Then green while it runs, the cost counting up, and back to red: not running, $0/h.",
               [["Login fails", "Key file missing, or the account has no rights", "Check ~/.nebius and the account's group"], ["No GPU available", "L40S is sold out in the region", "Try later, allow another GPU, or change the provider line"],
                ["Error rises or stays flat", "Too few or inconsistent demonstrations", "Review episodes before paying for more hours"], ["Training stopped early", "No new step for 15 minutes", "Read the last lines of the log; continue from the last saved version"], ["A machine is still listed", "Automatic shutdown did not finish", c("rp gpu stop --all") + ", then look at the Nebius console"]],
               "docker compose run --rm app rp train cube_in_box --steps 10 --on laptop   # free\ndocker compose run --rm app rp train cube_in_box --speed-test             # shows the plan, waits for yes\ndocker compose run --rm app rp train cube_in_box                          # shows the plan, waits for yes",
               "what the app does when credits “might run out”: stop, warn, or ask you.", arms=False),
        slice_(9, "Run the policy", "The arm does the task alone", ["Run a policy on the laptop with " + c("lerobot-rollout"), "The Remote module: the policy on a rented GPU, the motors here"],
               ["Put the cube where you recorded it", "Start with a low speed limit, hand at the switch", "Do 10 tries and note each result"], "The arm goes for the cube. Even 1 cube in the box out of 10 is a real first result.",
               [["It moves, pauses, moves", "Decisions take too long here", "Use the remote policy on a rented GPU"], ["It reaches the wrong place", "Camera moved since recording", "Put the camera back; compare with a recorded frame"],
                ["The remote policy is refused", "Robot description differs on both sides", "Same joint units, order and camera names on both"], ["Connection fails", "The port is closed on purpose", "Connect through an SSH tunnel to port 7447"]],
               "docker compose run --rm app rp run act_so100_cube_in_box --on laptop\ndocker compose run --rm app rp run act_so100_cube_in_box --on gpu",
               "whether a cube that touches the edge of the box counts."),
        slice_(10, "Sim twin", "A 3D arm that copies the real one", ["MuJoCo in the browser with the SO-ARM100 model, a cube and a box", "The Sim screen: mirror and replay first, try a policy later"],
               ["Move the leader and watch both arms", "Hold the arm straight up and compare", "Replay one of your recordings"], "Real and simulated joints within a few degrees of each other.",
               [["One joint turns the wrong way", "Different sign in the model", "Flip it in the joint table"], ["A constant offset", "Different zero position", "Add the offset once, per joint"], ["The picture is slow", "Hardware drawing is off in the browser", "Check chrome://gpu, or use 30 pictures per second"]],
               "docker compose up        # then open the Sim tab", "how the model's zero position maps to your arm's."),
        slice_(11, "Live site", "Your project, open to anyone", ["A demo mode of the same app, with no keys and no robot controls", "A GitHub Actions file that publishes it"],
               ["Turn on GitHub Pages in the repository settings", "Read the page as a stranger would", "Open it on your phone"], "The page at cuycorp.github.io/RobotPlayground: a movable 3D arm, your cube recordings and your result out of 10.",
               [["Page not found (404)", "Pages is off, or the first build is running", "Repository settings, Pages; then the Actions tab"], ["Empty page, no arm", "Files are looked for in the wrong folder", "Set the base path to /RobotPlayground/"], ["No videos", "The dataset is private or was renamed", "Check it in a private browser window"]],
               "git push                 # GitHub builds and publishes the page", "what a visitor sees first: the 3D arm, the video, or the result.", arms=False),
        slice_(12, "Arm specs", "See what the arm is made of, and how far each joint can move", ["A spec file for the SO-100: parts, motors, sensors, limits, each with its source. Another type of arm later means another file", "The Arm specs module and " + c("rp specs") + ", which compares the spec with the calibration of each arm. It opens no port", "The Arm specs screen: a 3D view with a slider from together to apart, and the joint limits beside it"],
               ["Run " + c("make specs") + " and read the six joints", "Read the label on one motor, and tell us its type and gears", "Open the Arm specs tab, pull the arm apart, click each motor", "Switch between leader and follower"],
               "The same limits in the terminal and on the screen, equal to the table in section 8. Clicking motor 3 selects the elbow. It works with both arms unplugged.",
               [["A joint shows “Not measured”", "No calibration file, or it is the wrist turn", "Calibrate that arm; for the wrist turn it is normal"], ["The measured range is much smaller than the model", "The joint was not moved to both ends, or something blocks it", "Move it by hand with the power off, then calibrate again. Not in the middle of a dataset"],
                ["A part floats in the wrong place", "The direction in which it is pulled out is wrong", "Correct that part in the spec file"], ["The 3D view is empty", "The browser has no 3D drawing (WebGL)", "Check chrome://gpu. The table of limits still works"]],
               "make specs              # both arms, in the terminal\nmake app                # then open the Arm specs tab",
               "when a measured range deserves a yellow warning. A small difference from the model is normal; a large one may be a calibration that did not reach the end.", arms=False),
    ]) + "</section>"


# ================================================================== assembly
def cover(pages):
    col = lambda p: "".join(f'<a href="#s{n}"><span>{n}. {t}</span><span>{pages.get(n, "")}</span></a>' for n, t, pp in TOC if pp == p)
    k = lambda i, b, t: f"<div>{icon(i, 20)}<b>{b}</b>{t}</div>"
    return f"""<section class="cover" style="break-before:auto"><h1>RobotPlayground</h1><p class="lead">Project definition, version 7. One app to connect, record, train and show your robot, <b>so100-fc</b>. First task: <b>put the cube in the box</b>.</p>
    <p><small>{DATE}</small></p><div class="kpi">{k("app-window", "Web app, two homes", "Full control on your laptop; a public showcase on GitHub Pages.")}{k("plug", "Any GPU provider", "Nebius first. Changing it is one line.")}
    {k("coins", "You approve each run", "A training plan shows time and cost first. Whole task: about $11 to $30 before tax.")}{k("camera", "Phone camera now", "The wrist camera already has its place.")}</div>
    <div class="toc"><div><h3>Part A. The plan</h3>{col("A")}</div><div><h3>Part B. Implementation</h3>{col("B")}
    <h3 style="margin-top:9mm">What changed since version 6</h3><p style="font-size:8.6pt;margin-top:5px"><b>New:</b> the arm itself: its motors, sensors and joint limits (section 8), the screen Arm specs, and slice 12, which builds it. The state of slices 0 to 6 is updated: they are built.</p></div></div></section>"""


def part(letter, title, text):
    return f'<section class="part"><p style="color:var(--blue);font-weight:600;font-size:12pt;margin:0 0 4pt">Part {letter}</p><h1>{title}</h1><p class="lead">{text}</p></section>'


def render(pages):
    TOC.clear()
    a = definition() + stack() + livesite() + calibration() + gpu() + credits() + cameras() + arm_section() + modules() + screens() + machine() + diagnosis() + compare()
    b = part("B", "Implementation", "The actual steps: files, commands, and what to do with the arms connected. Slices 0 to 6 are built. Slice 7 or slice 12 can come next.") + setup() + overview() + slices() + decide()
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>RobotPlayground: project definition v7</title><link rel="stylesheet" href="../style.css"></head>'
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
