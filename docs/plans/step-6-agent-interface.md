# Step 6: agent interface

**Goal:** an agent finds out what is wrong with seven tools, and only the owner can widen what is allowed. `explain` names the first step that fails.

## Decisions

- **Socket, change engine, log and MCP** come from Nekyia, commit 3031ece, as the assignment allows. The socket is `/run/vas/vas.sock`, for root and the group `vas`.
- **Every change goes through one function:** who asks, emergency stop, preview, change limit, log, change, log. The system says who asks. Only user 0 is the owner.
- **`accept`, `range`, `resume` and `limit`** go through the socket too, so an agent that tries one gets the exact command for the owner.
- **Emergency stop and change limit** are part of what machines tell each other through the tunnel. So a stop on one machine reaches all others. The changes are counted on each machine.
- **What `explain` knows:** each machine looks at its own network every 5 seconds and tells the others through the tunnel what is wrong with it. So `explain` works from every machine, and needs no way to give orders to another one.
- **The last step of `explain`** opens a connection from inside the pod: `ip netns exec` starts Vas itself, so no other program is needed.
- **Large packets:** every 10 seconds a machine sends one message of 3,000 bytes, and the other one repeats it. `ping` is not one of the four allowed programs.
- **A repair that does not last** is made three times in an hour and then stopped, with `REPAIR_STOPPED`.
- **Account in the cluster:** it may also read pods and network policies, for `explain` and `RULES_NOT_ENFORCED`.

## Tasks

- [ ] Shared stop and limit, what each machine tells the others, repairs that stop
- [ ] Socket, change engine, log
- [ ] `status`, `addresses`, `doctor`, `report`
- [ ] `explain`
- [ ] `move`, `pause`, and the commands of the owner
- [ ] Command line and MCP
- [ ] `tests/agent.py` on GitHub: an agent user that tries everything, and ten planted faults

## End check

`tests/agent.py` prints `PASS` for a user that cannot widen the range, accept a machine or lift the stop, and for each planted fault, on x86-64 and arm64.
