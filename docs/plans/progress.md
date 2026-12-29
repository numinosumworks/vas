# Progress of the first version

- **Started:** 2026-12-29 15:20 CET
- **Deadline:** 2026-12-30 00:20 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up. `check` passed on x86-64 and arm64 in [run 52541040653](https://github.com/numinosumworks/vas/actions/runs/52541040653) | done |
| 1 | Throwaway test, results in [docs/proof.md](../proof.md). Passed on x86-64 and arm64. The review by a second agent is still open | busy |
| 2 | Changes that take themselves back, [plan](step-2-taking-changes-back.md). The [first run](https://github.com/numinosumworks/vas/actions/runs/52547130103) of `tests/takeback.py` failed: two mistakes in Vas and two in the test, all repaired. A new run has to show it | busy |
| 3 | Pods on one machine, [plan](step-3-pods-on-one-machine.md). [Run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384) of `tests/pods.py` passed on x86-64 (virtual machine) and arm64 (network namespaces): 1,000 pods, no address used twice or left over, without the service. The review is still open | busy |
| 4 | Several machines, [plan](step-4-several-machines.md). The code and quick tests are there, `tests/machines.py` has not passed yet | busy |
| 5 | Home addresses | open |
| 6 | Agent interface | open |
| 7 | Install, switch, upgrade, rollback, uninstall | open |
| 8 | Skills, documents and the full list | open |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [ ] | The official tests of Kubernetes for the network, except the rules between pods | | Not tested |
| [x] | 1,000 pods are started and removed, no address is used twice and none is left over | `tests/pods.py` | Passed in [run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384), x86-64 in a virtual machine and arm64 in network namespaces |
| [ ] | Starting a pod works while the service of Vas is stopped | `tests/pods.py` | Passed in [run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384), x86-64 in a virtual machine and arm64 in network namespaces. The service does not exist yet, so this runs again after step 4 |
| [ ] | A machine loses power 100 times, and its address answers on another machine within 30 seconds each time | | Not tested |
| [ ] | The control server is stopped, and all home addresses still answer | | Not tested |
| [ ] | Machines are cut off from each other in every combination, and two never answer for the same address | | Not tested |
| [ ] | Every kind of change is made badly on purpose, and the machine is reachable again within three minutes | | Not tested |
| [ ] | Vas is stopped by force during every kind of change, with the same result | | Not tested |
| [ ] | The rules of k3s, Docker and the owner are the same before installing and after uninstalling | | Not tested |
| [ ] | Traffic between machines cannot be read on the home network | | Not tested |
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
| The tunnel uses UDP 51830 | The owner decided this on 29 December 2026. The throwaway program in `proof/` keeps 51820, because its result was made with it |

## From the owner during the night

On 29 December 2026 the owner approved the agreement between the works, `blood/compatibility.md` in the shared rules, as rule L8. For Vas the message names two points:

| Point | State |
|---|---|
| UDP 51830 for the tunnel | done, with a test |
| `connect --config FILE` with a token | built with quick tests, not yet proven on a real machine |
| Compare everything else in this repository with the agreement | blocked, see below |

## Blocked

**The agreement itself was not read.** The file was asked for once on the main branch of `numinosumworks/.github` and the answer was empty. The rules on that branch had no L8. A second call, which also looked at the other branches and pull requests, was refused, so it was not repeated. It asked for a field with "merge" in its name, and `.claude/settings.json` refuses `gh api` with that word. At 16:10 the file was still not on the main branch. Nothing in this repository was compared with the agreement, apart from the two points above.

What the owner has to do: merge the agreement, or put its text in this repository, or allow reading the branch that has it.

## Next

Build step 2 from its plan. In step 4, build `connect --config FILE` with a token. Compare this repository with the agreement (rule L8) as soon as its text can be read. Let a second agent review step 1 as soon as the Mac has room for one.
