# 3D shapes of the SO-100

## All shapes except the handle and the trigger

From [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie/tree/71f066ad0be9cd271f7ed58c030243ef157af9f4/trs_so_arm100), folder `trs_so_arm100/assets`, commit `71f066a`. The files are not changed; the shapes for collisions are left out.

## `Handle.stl` and `Trigger.stl`, only for the leader

From [SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100/tree/141aea7bcac2744d92998e30268c413202a56f96/STEP/SO100/Leader_Specific), file `SO_5DOF_ARM100_Assembly.step`, commit `141aea7`. In that file they are `Wrist_Roll_05m_Leader_02ba` and `Trigger_04e`.

Changed for this project: turned from STEP into STL, in metres, with 5000 triangles each (at most 0.06 mm from the original), and moved to the same zero point as `Fixed_Jaw.stl` and `Moving_Jaw.stl`.

## Licence

Licence: Apache 2.0, see `LICENSE`. The arm was designed by [The Robot Studio](https://github.com/TheRobotStudio/SO-ARM100).

Where each part sits is in `src/rp/arms/so100.yaml`.
