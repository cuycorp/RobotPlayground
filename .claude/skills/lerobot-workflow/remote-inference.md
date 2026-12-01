# Remote inference (LeRobot async)

The policy runs in `policy_server` on a GPU machine; `robot_client` on the laptop streams observations and executes the returned action chunks. Transport is gRPC; reach the server through an SSH tunnel (`ssh -L 8080:localhost:8080 <vm>`), never an open port.

Server (GPU VM):
```bash
python -m lerobot.async_inference.policy_server --host=localhost --port=8080
```

Client (laptop, `lerobot` env):
```bash
python -m lerobot.async_inference.robot_client \
  --server_address=localhost:8080 \
  --robot.type=so100_follower --robot.port=<follower by-id> --robot.id=magnus_follower \
  --robot.cameras='<same camera dict as recording>' \
  --policy_type=act --pretrained_name_or_path=cuycorp/<policy-name> \
  --policy_device=cuda --actions_per_chunk=50 --chunk_size_threshold=0.5 \
  --task="<same task sentence as the dataset>"
```

Both ends must run the same LeRobot version: a mismatch shows up as a pickle error in `receive_actions`.

Before a GPU server, try ACT locally with `--policy_device=cpu`: ~1.2 s per chunk on this laptop is workable with chunking. Log the success rate over 10 trials for every deployment.
