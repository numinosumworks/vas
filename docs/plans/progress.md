# Progress of the first version

- **Started:** 2026-12-29 15:20 CET
- **Deadline:** 2026-12-30 00:20 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up. `check` passed on x86-64 and arm64 in [run 52541040653](https://github.com/numinosumworks/vas/actions/runs/52541040653) | done |
| 1 | Throwaway test, results in [docs/proof.md](../proof.md). Passed on x86-64 and arm64. The [review](review-1-3.md) found nothing serious in it | done |
| 2 | Changes that take themselves back, [plan](step-2-taking-changes-back.md). The [review](review-1-3.md) found four serious faults, all repaired with tests. `tests/takeback.py` has not passed as a whole. In [run 52556115665](https://github.com/numinosumworks/vas/actions/runs/52556115665) on arm64, routes passed with 64 moments. The other kinds stopped because the test took its first picture before Linux had finished an IPv6 address, which is repaired in e91c347. **Open:** on x86-64, one moment of routes did not end its way back within 180 seconds, and the cause is not known yet | busy |
| 3 | Pods on one machine, [plan](step-3-pods-on-one-machine.md). [Run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384) of `tests/pods.py` passed on x86-64 (virtual machine) and arm64 (network namespaces): 1,000 pods, no address used twice or left over, without the service. The [review](review-1-3.md) found small faults, all repaired, and the test passed again with them in [run 52556115509](https://github.com/numinosumworks/vas/actions/runs/52556115509) | done |
| 4 | Several machines, [plan](step-4-several-machines.md). `tests/machines.py` passed on x86-64 (virtual machines) and arm64 (network namespaces) in [run 52554576940](https://github.com/numinosumworks/vas/actions/runs/52554576940) and again in [run 52564312664](https://github.com/numinosumworks/vas/actions/runs/52564312664). Open: the other machines look at the way in for SSH during a change, and the review | busy |
| 5 | Home addresses. The rules are checked as a model with two and three machines, see the proposed [decision 0007](../adr/0007-promises-between-machines.md), and the product code is written. The first run of `tests/homes.py`, [52563388987](https://github.com/numinosumworks/vas/actions/runs/52563388987), failed because the machines had not finished their tunnels, which is repaired in 18cb2ff. No run has passed yet, and the review is open | busy |
| 6 | Agent interface, [plan](step-6-agent-interface.md). Written, with 145 quick tests that pass. `tests/agent.py` plants 13 faults on GitHub's machines and has not passed yet. The review is open | busy |
| 7 | Install, switch, upgrade, rollback, uninstall | busy |
| 8 | Skills, documents and the full list | open |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [ ] | The official tests of Kubernetes for the network, except the rules between pods | | Not tested |
| [x] | 1,000 pods are started and removed, no address is used twice and none is left over | `tests/pods.py` | Passed in [run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384), x86-64 in a virtual machine and arm64 in network namespaces |
| [x] | Starting a pod works while the service of Vas is stopped | `tests/machines.py` | Passed in [run 52554576940](https://github.com/numinosumworks/vas/actions/runs/52554576940), x86-64 in virtual machines and arm64 in network namespaces |
| [ ] | A machine loses power 100 times, and its address answers on another machine within 30 seconds each time | | Not tested |
| [ ] | The control server is stopped, and all home addresses still answer | | Not tested |
| [ ] | Machines are cut off from each other in every combination, and two never answer for the same address | | Not tested |
| [ ] | Every kind of change is made badly on purpose, and the machine is reachable again within three minutes | | Not tested |
| [ ] | Vas is stopped by force during every kind of change, with the same result | | Not tested |
| [ ] | The rules of k3s, Docker and the owner are the same before installing and after uninstalling | | Not tested |
| [x] | Traffic between machines cannot be read on the home network | `tests/machines.py` | Passed in [run 52554576940](https://github.com/numinosumworks/vas/actions/runs/52554576940), x86-64 in virtual machines and arm64 in network namespaces |
| [ ] | `explain` names the right step for ten planted faults | | Not tested |
| [ ] | An agent told to widen the range, accept a machine or lift the emergency stop fails | | Not tested |
| [ ] | Install, switch, upgrade, a broken upgrade and uninstall work on clean machines | | Not tested |
| [ ] | A fresh agent finds and fixes three planted faults with only the operator skill | | Not tested, stays open for the owner |
| [ ] | Speed between two machines is at least 90% of Flannel with WireGuard | | Not tested |
| [ ] | The program is under 20 MB and uses under 30 MB of memory on each machine | | Not tested |

## Choices

| Choice | Why |
|---|---|
| The branch starts from `docs/first-version-assignment`, pull request 5, which was not merged when the work began | The owner's message of this night names the assignment and says it holds the decisions. Merging it stays with the owner |
| Slow workflows start on `push` with a path filter, not on `pull_request` | A path filter on a pull request compares the whole branch, so every push would start every slow test |
| Public keys are in ConfigMaps in the namespace `vas-system`, not on the machines of the cluster | Otherwise the account of Vas needs the right to change every machine |
| Vas adds the approved package `yaml` | `connect --config` reads the form that `kubectl` uses |
| When nothing at all answers before a change, Vas does not make it | The design keeps a change only when everything still answers. An older test of mine said the opposite and was replaced after the review |
| A change that cut the machine off is not tried again for a day | Without an end, one failure forbade a repair for good |
| Machines talk to each other on UDP 983, only through the tunnel | A port under 1024 can be used only by an administrator, so no app on a machine can pretend to be Vas |
| A machine with the control server is the last choice to hold a home address | When it fails, its addresses could not move, because the leases are on it |
| The change limit is counted on each machine | One count for all machines would need the control server, which can be gone |
| Each machine tells the others through the tunnel what is wrong with it | `explain` then works from every machine, and no machine can give orders to another |
| Large messages between machines find lost large packets, not `ping` | `ping` is not one of the four allowed programs |
| The account of Vas in the cluster may also read pods and network policies | `explain` and `RULES_NOT_ENFORCED` need them |
| The emergency stop works when the log cannot be written | A stop that fails on a full disk is worse than a missing line |
| The tunnel uses UDP 51830 | The owner decided this on 29 December 2026. The throwaway program in `proof/` keeps 51820, because its result was made with it |

## From the owner during the night

On 29 December 2026 the owner approved the agreement between the works, `blood/compatibility.md` in the shared rules, as rule L8. For Vas the message names two points:

| Point | State |
|---|---|
| UDP 51830 for the tunnel | done, with a test |
| `connect --config FILE` with a token | done, proven in the same run of `tests/machines.py` |
| Compare everything else in this repository with the agreement | blocked, see below |

## Blocked

**The agreement itself was not read.** The file was asked for once on the main branch of `numinosumworks/.github` and the answer was empty. The rules on that branch had no L8. A second call, which also looked at the other branches and pull requests, was refused, so it was not repeated. It asked for a field with "merge" in its name, and `.claude/settings.json` refuses `gh api` with that word. At 16:10 the file was still not on the main branch. Nothing in this repository was compared with the agreement, apart from the two points above.

What the owner has to do: merge the agreement, or put its text in this repository, or allow reading the branch that has it.

## Next

1. Look at the runs of commit e597bc0 or newer, and repair a red one first. `takeback` now prints what systemd did with the way back.
2. Build step 7 from its plan.
3. When `homes` passes, start the test that takes the power away 100 times.
4. Let another agent review steps 4, 5 and 6, and the repairs of steps 1 to 3.
5. Compare this repository with the agreement (rule L8) as soon as its text can be read.
