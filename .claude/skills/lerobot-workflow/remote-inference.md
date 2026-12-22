# Remote inference (LeRobot 0.7)

The policy runs in `lerobot-policy-server` on a GPU machine; `lerobot-rollout --inference.type=remote` on the laptop keeps the cameras and motors and executes the returned action chunks. Transport is Zenoh (extra `lerobot[remote]`), port 7447. The older `lerobot.async_inference` (gRPC) scripts exist only in 0.5.x/0.6-era code and are gone in 0.7.0.

1. Get a working local rollout first: `lerobot-rollout --policy.path=cuycorp/<policy> --robot.type=so100_follower ...`. ACT on this laptop is an estimated 1.2 s per 100-action chunk, workable for a first try.
2. Server (GPU VM): copy `examples/remote_inference/server.yaml`, set the model, features, `robot_type` and `semantics`, then `lerobot-policy-server --config_path=server.yaml`.
3. Reach it through an SSH tunnel (`ssh -L 7447:localhost:7447 <vm>`), never an open port.
4. Client (laptop): the local rollout command without `--policy.path`, plus `--inference.type=remote --inference.endpoint=tcp/127.0.0.1:7447 --inference.deployment=<name> --inference.semantics=<name>`. Deployment, semantics, joint order, units and camera names must match the server.

Docs: huggingface.co/docs/lerobot/en/remote_inference. Not yet run on this hardware. Use the same LeRobot version on both ends, and log the success rate over 10 trials for every deployment.
