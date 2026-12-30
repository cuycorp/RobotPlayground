# RobotPlayground

The language for connecting, recording, training and running the robot `so100-fc`, a pair of SO-100 arms.

## Hardware

**Arm**:
One physical SO-100 robot arm, with its six motors.
_Avoid_: Robot (that is the pair), device

**Adapter**:
The electronic board on an **Arm** that joins its motors to the USB cable. It carries the serial number; the cable has none.
_Avoid_: Cable, port, motor board

**Role**:
What an **Arm** is for: *leader* (moved by hand) or *follower* (does the work).
_Avoid_: Type, side

**Calibration**:
The ruler that turns the raw numbers of an **Arm**'s motors into joint angles. It is kept in the motors and in a file, and is not a position to return to.
_Avoid_: Home position, reset

**Joint limit**:
How far one joint can turn, in degrees. The *measured* limit comes from the **Calibration** of that **Arm**; the *model* limit comes from the 3D model and is approximate.
_Avoid_: Range, step limit (that is about speed)

**Exterior camera**:
The camera that sees the whole table. Today it is the user's phone.
_Avoid_: Webcam, main camera

**Wrist camera**:
A camera on the gripper of the follower. Its place is empty now; an empty place is never a failure.
_Avoid_: Second camera

**Step limit**:
How far ahead of the follower its next goal may be, measured from where it is now. It limits speed and force, not the final pose.
_Avoid_: Speed limit, safety limit

## Recording

**Demonstration**:
One time doing the task by hand with the leader, recorded with the pictures and the poses of both arms. In a dataset it is an *episode*, and the first one is number 1.
_Avoid_: Take, sample, trajectory

**Session**:
One start of a teleoperation, a recording or a replay, until both arms are limp again.
_Avoid_: Run (that is a **Training run**)

**Replay**:
The follower repeats one **Demonstration** alone. It shows whether the recording is good; no policy is involved.
_Avoid_: Playback, policy run

## Training

**Training run**:
One training of a policy on a rented GPU, from start to stop.
_Avoid_: Job, session

**Training plan**:
The overview of one **Training run** (what it trains on, how long, what it costs) that the user reads and approves before a GPU is rented.
_Avoid_: Estimate, budget, limit
