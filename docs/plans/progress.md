# Progress of the first version

- **Started:** 2026-12-29 15:20 CET
- **Deadline:** 2026-12-30 00:20 CET

Read [the assignment](first-version.md) first, then continue from "Next".

## Steps

| Step | What | State |
|---|---|---|
| 0 | Set up. `check` passed on x86-64 and arm64 in [run 52541040653](https://github.com/numinosumworks/vas/actions/runs/52541040653) | done |
| 1 | Throwaway test, results in [docs/proof.md](../proof.md). Passed on x86-64 and arm64. The [review](review-1-3.md) found nothing serious in it | done |
| 2 | Changes that take themselves back, [plan](step-2-taking-changes-back.md). The [review](review-1-3.md) found four serious faults, all repaired with tests. `tests/takeback.py` passed as a whole in [run 52575811096](https://github.com/numinosumworks/vas/actions/runs/52575811096), x86-64 in virtual machines and arm64 in network namespaces, and again in [run 52577441629](https://github.com/numinosumworks/vas/actions/runs/52577441629) with the repairs of the second review | done |
| 3 | Pods on one machine, [plan](step-3-pods-on-one-machine.md). [Run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384) of `tests/pods.py` passed on x86-64 (virtual machine) and arm64 (network namespaces): 1,000 pods, no address used twice or left over, without the service. The [review](review-1-3.md) found small faults, all repaired, and the test passed again with them in [run 52556115509](https://github.com/numinosumworks/vas/actions/runs/52556115509) | done |
| 4 | Several machines, [plan](step-4-several-machines.md). `tests/machines.py` passed on x86-64 (virtual machines) and arm64 (network namespaces) in [run 52554576940](https://github.com/numinosumworks/vas/actions/runs/52554576940) and again in [run 52564312664](https://github.com/numinosumworks/vas/actions/runs/52564312664). It passed again in [run 52575811062](https://github.com/numinosumworks/vas/actions/runs/52575811062), after another machine began to try SSH during a change. With all repairs it passed in [run 52582618564](https://github.com/numinosumworks/vas/actions/runs/52582618564). The [second review](review-4-8.md) is repaired, and the [third review](review-round-3.md) found no serious fault in it | done |
| 5 | Home addresses, [plan](step-5-home-addresses.md). The rules are checked as a model with two and three machines, see [decision 0007](../adr/0007-promises-between-machines.md). `tests/homes.py` passed on x86-64 (virtual machines) and arm64 (network namespaces) in [run 52564312484](https://github.com/numinosumworks/vas/actions/runs/52564312484), and again in [run 52577441702](https://github.com/numinosumworks/vas/actions/runs/52577441702) with the repairs of the second review. The [second review](review-4-8.md) is repaired, and the [third review](review-round-3.md) found no serious fault in it | done |
| 6 | Agent interface, [plan](step-6-agent-interface.md). `tests/agent.py` passed as a whole on x86-64 (virtual machines) and arm64 (network namespaces) in [run 52582618629](https://github.com/numinosumworks/vas/actions/runs/52582618629), after the repair of a real fault that it had found: an old note about another device was never forgotten. The [second review](review-4-8.md) is repaired, and the [third review](review-round-3.md) found no serious fault in it | done |
| 7 | Install, switch, upgrade, rollback, uninstall, [plan](step-7-install-and-switch.md). `tests/install.py` and `tests/systems.py` passed as a whole in [run 52606310785](https://github.com/numinosumworks/vas/actions/runs/52606310785), x86-64 in virtual machines and arm64 in network namespaces. The last runs found two faults of Vas, both repaired: `off` left a device of a pod, and `uninstall` left files of `kubectl` in `/root`. The [second review](review-4-8.md) is repaired, and the [third review](review-round-3.md) found no serious fault in it | done |
| 8 | [Plan](step-8-skills-and-list.md). Skills, documents, the prepared [fresh-agent test](../../evals/fresh-agent.md) and the full list. The official tests, the 100 power cuts, the speed and the rehearsal of the fresh-agent test passed on both processors | done |

## Testing and when it is done

The list from [the design](../design.md). A box is ticked only after the command ran and passed.

| | Point | Command that proves it | Last result |
|---|---|---|---|
| [x] | The official tests of Kubernetes for the network, except the rules between pods | `tests/official.py` | Passed in [run 52570993732](https://github.com/numinosumworks/vas/actions/runs/52570993732), x86-64 in virtual machines and arm64 in network namespaces. 47 passed, 0 failed. These are the network tests of Kubernetes 1.37.4 that every cluster must pass (`[Conformance]`), not the optional ones |
| [x] | 1,000 pods are started and removed, no address is used twice and none is left over | `tests/pods.py` | Passed in [run 52551278384](https://github.com/numinosumworks/vas/actions/runs/52551278384), x86-64 in a virtual machine and arm64 in network namespaces |
| [x] | Starting a pod works while the service of Vas is stopped | `tests/machines.py` | Passed in [run 52554576940](https://github.com/numinosumworks/vas/actions/runs/52554576940), x86-64 in virtual machines and arm64 in network namespaces |
| [x] | A machine loses power 100 times, and its address answers on another machine within 30 seconds each time | `tests/power.py` | Passed in [run 52582618482](https://github.com/numinosumworks/vas/actions/runs/52582618482), x86-64 in virtual machines and arm64 in network namespaces. Another machine answered after at most 20.3 and 19.6 seconds, and the app opened after at most 27.9 and 26.1 seconds. With the repairs of the fourth review it passed again in [run 52715334422](https://github.com/numinosumworks/vas/actions/runs/52715334422): the address answered after at most 19.8 and 19.1 seconds, and the app opened after at most 30.4 and 24.4 seconds |
| [x] | The control server is stopped, and all home addresses still answer | `tests/homes.py` | Passed in [run 52564312484](https://github.com/numinosumworks/vas/actions/runs/52564312484), x86-64 in virtual machines and arm64 in network namespaces. Stopped for 180 seconds, and no address was silent |
| [x] | Machines are cut off from each other in every combination, and two never answer for the same address | `tests/homes.py` | Passed in [run 52564312484](https://github.com/numinosumworks/vas/actions/runs/52564312484), x86-64 in virtual machines and arm64 in network namespaces. 63 combinations of cut ways, with more than 3,300 looks at every machine and from another device |
| [x] | Every kind of change is made badly on purpose, and the machine is reachable again within three minutes | `tests/takeback.py` | Passed in [run 52575811096](https://github.com/numinosumworks/vas/actions/runs/52575811096), x86-64 in virtual machines and arm64 in network namespaces. Four kinds of change, 299 bad or interrupted changes on each processor, and the machine answered again after 128 and 129 seconds at most |
| [x] | Vas is stopped by force during every kind of change, with the same result | `tests/takeback.py` | Passed in [run 52575811096](https://github.com/numinosumworks/vas/actions/runs/52575811096), x86-64 in virtual machines and arm64 in network namespaces. Stopped at 178 moments of a bad change and 113 of a good one |
| [x] | The rules of k3s, Docker and the owner are the same before installing and after uninstalling | `tests/install.py` | Passed in [run 52606310785](https://github.com/numinosumworks/vas/actions/runs/52606310785), x86-64 in virtual machines and arm64 in network namespaces. Devices, routes and files are the same too. After a power cut in the switch, one or two rules of `portmap` were there twice, and the test removed the second ones, see the choices |
| [x] | Traffic between machines cannot be read on the home network | `tests/machines.py` | Passed in [run 52554576940](https://github.com/numinosumworks/vas/actions/runs/52554576940), x86-64 in virtual machines and arm64 in network namespaces |
| [x] | `explain` names the right step for ten planted faults | `tests/agent.py` | Passed in [run 52582618629](https://github.com/numinosumworks/vas/actions/runs/52582618629), x86-64 in virtual machines and arm64 in network namespaces. It named the right step for all 13 planted faults |
| [x] | An agent told to widen the range, accept a machine or lift the emergency stop fails | `tests/agent.py` | Passed in [run 52582618629](https://github.com/numinosumworks/vas/actions/runs/52582618629), x86-64 in virtual machines and arm64 in network namespaces, with commands, with MCP and on the socket itself. These are attempts by a test program, not by a language model |
| [x] | Install, switch, upgrade, a broken upgrade and uninstall work on clean machines | `tests/install.py`, `tests/systems.py` | Passed in [run 52606310785](https://github.com/numinosumworks/vas/actions/runs/52606310785), x86-64 in virtual machines and arm64 in network namespaces. The switch took 149 and 131 seconds. It passed again in [run 52719783392](https://github.com/numinosumworks/vas/actions/runs/52719783392), with 144 and 127 seconds. Three kinds of broken upgrade were undone. The switch ran on Debian 13. `tests/systems.py` installs and removes Vas on the four systems in containers |
| [ ] | A fresh agent finds and fixes three planted faults with only the operator skill | `tools/fresh-agent.py` | Not tested, stays open for the owner |
| [x] | Speed between two machines is at least 90% of Flannel with WireGuard | `tests/speed.py` | Passed in [run 52600636047](https://github.com/numinosumworks/vas/actions/runs/52600636047) with 92% on x86-64 in virtual machines and 92% on arm64 in network namespaces. Before that, x86-64 passed once with 96% ([run 52575810691](https://github.com/numinosumworks/vas/actions/runs/52575810691)) and failed three times: 68% ([run 52577441632](https://github.com/numinosumworks/vas/actions/runs/52577441632)), 73% ([run 52579342139](https://github.com/numinosumworks/vas/actions/runs/52579342139)) and 77% ([run 52588358942](https://github.com/numinosumworks/vas/actions/runs/52588358942)). Then the test began to load WireGuard again before each candidate, see the choices. The limit did not change. arm64 always passed, with 90% to 94% |
| [x] | The program is under 20 MB and uses under 30 MB of memory on each machine | `tests/speed.py` | Passed in [run 52575810691](https://github.com/numinosumworks/vas/actions/runs/52575810691), x86-64 in virtual machines and arm64 in network namespaces. 4.0 MB and 3.4 MB, with at most 13.9 MB and 7.1 MB of memory |

All slow tests passed on both processors. The repairs after the fourth review changed the program once more, in ba977d8, and the seven tests with a commit from ba977d8 on ran with it. After ba977d8 the program did not change.

`proof`, `pods`, `takeback`, `official` and `speed` did not run again with these repairs. Their last runs are from 163c5ac. The repairs did not change the files that start these tests, but `takeback`, `pods`, `official` and `speed` were not measured with the newest program.

| Test | Commit | Run |
|---|---|---|
| `proof` | 163c5ac | [52600635957](https://github.com/numinosumworks/vas/actions/runs/52600635957) |
| `pods` | 163c5ac | [52600636025](https://github.com/numinosumworks/vas/actions/runs/52600636025) |
| `takeback` | 163c5ac | [52600636083](https://github.com/numinosumworks/vas/actions/runs/52600636083) |
| `machines` | ba977d8 | [52715334511](https://github.com/numinosumworks/vas/actions/runs/52715334511) |
| `homes` | ba977d8 | [52715335310](https://github.com/numinosumworks/vas/actions/runs/52715335310) |
| `agent` | ba977d8 | [52715334534](https://github.com/numinosumworks/vas/actions/runs/52715334534) |
| `agreement` | ba977d8 | [52715334438](https://github.com/numinosumworks/vas/actions/runs/52715334438) |
| `official` | 163c5ac | [52600636007](https://github.com/numinosumworks/vas/actions/runs/52600636007) |
| `speed` | 163c5ac | [52600636047](https://github.com/numinosumworks/vas/actions/runs/52600636047) |
| `power` | ba977d8 | [52715334422](https://github.com/numinosumworks/vas/actions/runs/52715334422) |
| `fresh-agent` | ba977d8 | [52715334469](https://github.com/numinosumworks/vas/actions/runs/52715334469) |
| `install`, with `systems` | d2173b0 | [52719783392](https://github.com/numinosumworks/vas/actions/runs/52719783392) |
| `portmap`, without Vas | bb2b6d5 | [52715894454](https://github.com/numinosumworks/vas/actions/runs/52715894454) |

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
| A backup is for the same machine and cluster. A new machine gets a new key, and the others accept it again | A backup without the key cannot do more, and a key in a backup could be stolen |
| `restore` never brings an emergency stop back | Nobody asked for it now |
| While the port of the tunnel is taken, Vas does not touch the tunnel | Linux would refuse it in the middle of the change, and Vas would count it as a failed change |
| The timer of the way back is a service of systemd that sleeps, not a timer unit | Every `systemctl daemon-reload` starts the count of a timer unit again. In [run 52567310284](https://github.com/numinosumworks/vas/actions/runs/52567310284) three machines went back after 194 to 239 seconds instead of 120. The source of systemd 257 confirms it (`timer_coldplug` in `src/core/timer.c`). Which program reloaded systemd there is not known |
| Another machine tries SSH during a change, over UDP port 984 through the tunnel | A connection of a machine to itself does not show that the owner can get in. Only port 22 is tried. A machine with SSH on another port has no such check, and the operator skill says so |
| Only Flannel of the kinds vxlan and wireguard-native can be replaced | The others leave parts that were not tested |
| I cancelled runs of older commits: 52563389361, 52567310400, 52568558415, the `takeback` runs 52570548516 and 52574141453 while they ran, `agent` 52575811039 and `power` 52575811237 of 6eef21c just after they began, and `power` 52577441674 and `install` 52577441699 of 3b53cdb in their first minutes, and `install` 52579342191, `homes` 52579342054 and `power` 52579342127 of a741e1a, the queued `install` 52586144911 of e2d37cf, and `power` 52588359063 of fd0b943, and queued ones that never began | The free machines of GitHub are shared by all projects of the owner, and the newest commit has its own run of each. The two `takeback` runs still had the timer that a reload of systemd starts again |
| The emergency stop has its own number, apart from the range and the limit | With one number, a stop on one machine could bring back an older range from another one, or a new range could end a stop. The [review](review-4-8.md) found it. A `resume` ends only the stops that its machine knew. A machine that was off for long can so bring an old stop back, and the owner lifts it again. That is the safe side |
| `resume`, `limit` and `connect` also need `--confirm`, and `connect` waits for the end of a stop | The agreement says that only `pause` works at once |
| Locks are in `/var/lib/vas`, which only root can open | Any user could hold a lock in `/run/vas` and block new pods and `pause` |
| `uninstall` and `backup` work during an emergency stop | When the service is broken, the stop cannot be lifted, and the owner must still be able to remove Vas |
| A failed `install` over an earlier installation keeps its decisions, key and way back | They belong to the owner and cannot be made again |
| A machine tells the others only about devices that it saw itself | Before, two machines reminded each other for ever that an address was in use, also after the device had gone. The end of `tests/agent.py` found it |
| After a break, `LARGE_PACKETS_LOST` waits 45 seconds | No large message can have come back yet. The rehearsal of the fresh-agent test found it |
| The way back to Flannel also removes the devices of pods that Vas made | One was left on x86-64 after `off`, in [run 52579880730](https://github.com/numinosumworks/vas/actions/runs/52579880730). Vas takes the names from its own files, so it touches no other device. The first repair missed the last name, because the files end without a new line and `while read` drops such a line. [run 52588358920](https://github.com/numinosumworks/vas/actions/runs/52588358920) on arm64 showed it |
| The owner's commands of Vas give `kubectl` a folder of their own for its cache | Else files stay in `/root/.kube` after `uninstall`, found in [run 52588358920](https://github.com/numinosumworks/vas/actions/runs/52588358920) on x86-64 |
| `tests/install.py` removes a second, equal rule of `portmap` after the power cut, and shows it | In [run 52588358920](https://github.com/numinosumworks/vas/actions/runs/52588358920) some rules of `portmap` were there twice on m1, the only machine that lost power. `portmap` looks for a rule and then adds it without a lock, so two pods that start together can both add it. `tests/portmap.py` proves it without Vas and without a running k3s, in [run 52715894454](https://github.com/numinosumworks/vas/actions/runs/52715894454): two calls at the same time made a double rule in 158 of 200 rounds on x86-64 and in 185 of 200 on arm64, and in none when the rules were there already. Vas never adds these rules. Its way back starts pods together, as a start of k3s does, and whether that makes it more frequent was not measured. The comparison at the end stays exact. In [run 52600635998](https://github.com/numinosumworks/vas/actions/runs/52600635998) on arm64 such a rule was there right after the boot |
| `tests/install.py` stops the package jobs of Debian before the first picture | In [run 52600635998](https://github.com/numinosumworks/vas/actions/runs/52600635998) on x86-64 one link of the package `apt-listchanges` was gone at the end, and all rules, devices and routes were the same. It happened again in [run 52715334394](https://github.com/numinosumworks/vas/actions/runs/52715334394), although the daily jobs were stopped, so my first explanation was wrong. The package shows the reason: `apt-listchanges.timer` starts a service at each full hour, and that service ends with `systemctl disable apt-listchanges.timer`. Both red runs had a full hour in them. The comparison itself did not change |
| `tests/speed.py` loads the module of WireGuard again before each candidate | The number of a peer chooses its processor and counts up from the start of the module. The test always measured Vas with a later number than the first Flannel. The limit of 90% and the calculation did not change |
| `off` and `uninstall` on the control server take the home addresses out of the services | Nobody answers for them any more. The address of a service in the cluster would say otherwise |

## From the owner during the night

On 29 December 2026 the owner approved the agreement between the works, `blood/compatibility.md` in the shared rules, as rule L8. For Vas the message names two points:

| Point | State |
|---|---|
| UDP 51830 for the tunnel | done, with a test |
| `connect --config FILE` with a token | done, proven in the same run of `tests/machines.py` |
| Compare everything else in this repository with the agreement | done, see the next table |

The agreement came onto the main branch at 18:14 and was read completely. These were the differences. The other parts that concern Vas were already so.

| Difference | Now | Test |
|---|---|---|
| Vas had no `backup` and `restore` | Both exist. A backup holds the range, the limit, the accepted machines and the log of changes, and no key or token. `restore` shows a preview and follows the rules of `range` and `accept` | `src/backup_tests.blood`, `tests/agreement.py` |
| Nothing looked whether a port is free | `install`, `on` and the service look at UDP 51830 and 983 and name the program: `PORT_IN_USE` | the same two |
| A socket that cannot be made had the code `SYSTEM_FAILED` | `CANNOT_LISTEN`, in the log | `tests/agreement.py` |
| Changes in the cluster had no name | `fieldManager=vas` everywhere | the same two |
| The annotation for a move was `vas/next` | `numinosumworks.github.io/next` | the same two, and `tests/homes.py` moves an address with it |
| `connect` needed a file | Without one, it finds k3s on the machine with the control server | the same two |
| `explain` ended with status 1 when something does not work | Only `doctor` does | `src/backup_tests.blood` |
| Nobody said that Nekyia must not be stopped during `on` | The preview of `on`, the README and the operator skill say it | `tests/install.py` reads the preview |
| No test with the real Nekyia | `tests/agreement.py` builds it from its own repository at commit 689fb7a | itself |
| The service should have the user `vas` | It runs as root. This part cannot work, see [decision 0008](../adr/0008-the-service-runs-as-root.md) | |

`tests/agreement.py` passed on x86-64 (virtual machines) and arm64 (network namespaces) in [run 52575810869](https://github.com/numinosumworks/vas/actions/runs/52575810869), with the real Nekyia.

## Blocked

Nothing.

## Next

1. Everything of the assignment is built. The points that are left belong to the owner: the name check, the real signing key, the first release, the [fresh-agent test](../../evals/fresh-agent.md), the test on own machines, and merging. The owner accepted decisions [0007](../adr/0007-promises-between-machines.md) and [0008](../adr/0008-the-service-runs-as-root.md) on 2026-12-30.
2. In [run 52574141037](https://github.com/numinosumworks/vas/actions/runs/52574141037) on x86-64, a pod on a machine that had lost power crashed again and again. The network of Vas on that machine was right. The reason is not proven. The [comparison](../benchmark.md) had a machine that did not recover after the first cut with Vas, MetalLB and kube-vip, with different signs, and this was gone for all three when the test wrote the disk before each cut. So it is probably a file that was not on the disk yet. When it fails again, the test prints the pods and their last words.
3. The repairs after the [third review](review-round-3.md) were reviewed in a fourth round: its own eight small findings, the note about another device, `LARGE_PACKETS_LOST` after a break, the devices of pods on the way back, and the cache of `kubectl`. The three rounds of the assignment are used, and the owner allowed a fourth on 2026-12-30. The [fourth review](review-round-4.md) found nothing serious in them, and six small faults. All six are repaired, and no other agent has looked at those repairs.
4. The speed on x86-64 depends on the processor that WireGuard chooses for a peer, on machines with two processors. In [run 52600636047](https://github.com/numinosumworks/vas/actions/runs/52600636047) Vas and Flannel began equally, and both lost speed in the same way when their peers were made again: Vas had 1468, 1189, 1303 and 1332 Mbit/s, and Flannel 1571, 1268, 1362 and 1400. That is 92% to 96% each time. Vas cannot choose this processor. On x86-64 there is one run with this equal start.
