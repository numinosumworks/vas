# Test cases for steps 2 and 3, from the design alone

2026-12-29. Written by the reviewer before opening `src/`, from `docs/design.md`, `docs/adr/`, `RULES.md`, `AGENTS.md` and `docs/plans/first-version.md`. "Mac" means that the case should be possible as a test without a network. "Lab" means that it needs a real Linux network.

## Changes that take themselves back

| Number | Case | Expected | Where |
|---|---|---|---|
| T1 | The timer cannot be started | Nothing in the network changes, and the caller gets an error | Mac |
| T2 | Order of one change | The saved state is complete on disk before the timer starts, and the timer runs before the first change | Mac |
| T3 | Vas is killed after each single step of a change | The timer alone puts back every step already made, without the program Vas | Lab |
| T4 | The machine loses power after the change and starts again | The saved state is still there and is put back after the start | Lab |
| T5 | Vas is killed while it is saving | A half file is never used to put something back, and nothing has changed | Mac |
| T6 | Someone else adds a rule, route or address between the change and the way back | It is still there afterwards | Mac for the plan, Lab for the effect |
| T7 | Something Vas wants to make already exists and belongs to someone else | The way back does not remove it | Mac |
| T8 | One step of the way back fails, for example because the thing is already gone | The remaining steps still run | Mac |
| T9 | One of router, other machines, pods or SSH stops answering | The change is taken back. The answer is `CHANGE_TAKEN_BACK` and names the check that failed | Mac |
| T10 | Something did not answer before the change either | It is not a reason to say that the change is good without checking anything | Mac |
| T11 | The timer fires while Vas is confirming the change | The result is either the whole change or the whole old state, and the answer says which | Lab |
| T12 | A second change starts while the first is not confirmed | It is refused, and the first saved state is not overwritten | Mac |
| T13 | The way back runs twice | The second run changes nothing and damages nothing | Mac |

## Input that is refused

| Number | Case | Expected | Where |
|---|---|---|---|
| I1 | A container id with `/`, `..`, a space, a newline, a leading `-`, or empty | Refused, and no path outside the folder of Vas is touched | Mac |
| I2 | An interface name longer than 15 characters, or with `/`, a space, `;` or a leading `-` | Refused before it reaches `ip` | Mac |
| I3 | A network namespace path that is relative, has `..`, or starts with `-` | Refused | Mac |
| I4 | A pod range such as `10.42.0.0/33`, `10.42.0.0/-1`, `10.42.0.0`, `300.1.1.1/24`, `010.42.0.0/24`, or with `; flush ruleset` behind it | Refused before it reaches `ip` or `nft` | Mac |
| I5 | An IPv6 range | Refused with a message that IPv6 is not in the first version | Mac |
| I6 | Broken JSON, JSON of the wrong kind, or an unknown CNI command or version | An error in the form of CNI, no crash | Mac |
| I7 | A damaged saved state or address file | An error. It is not read as "nothing in use" | Mac |

## Pods and their addresses

| Number | Case | Expected | Where |
|---|---|---|---|
| P1 | Two pods start at the same moment | Two different addresses | Mac if the lock can be tested, otherwise Lab |
| P2 | The network address, the bridge's own address and the broadcast address | Never given to a pod | Mac |
| P3 | The range is full | `NO_ADDRESS_LEFT`, and no address outside the range or already in use | Mac |
| P4 | A pod is removed twice, or was never added | Success both times, and the address of another pod stays | Mac |
| P5 | The same pod is added twice | Not two addresses that stay in use | Mac |
| P6 | Vas is killed after it kept an address and before the pod is connected | The address comes back by removing the pod or by cleaning up | Mac for the file, Lab for the whole |
| P7 | An address is freed while the pod still has its connection | Not given to a new pod until the old connection is gone | Lab |
| P8 | A pod with two interfaces, of which one is removed | Only the address of that interface is freed | Mac |
| P9 | The machine restarts | Addresses of pods that no longer exist are freed, and those of living pods are not | Lab |
| P10 | The service of Vas is stopped | Adding and removing a pod still work | Lab |
| P11 | The cluster gives the machine another range | Pods with an old address keep it recorded, and new pods get an address from the new range | Mac |
| P12 | `CHECK` for a pod whose connection or address is gone | An error, not success | Lab |
| P13 | Clean-up (`GC`) with a list of living pods | Everything not on the list is freed, and everything on it stays | Mac |
