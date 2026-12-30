# Fourth review: the last repairs

2026-12-30. By an agent that did not write the code. The owner allowed this fourth round. Reviewed: the difference between `3b53cdb` and `e0650f7`. The findings of the third review are in [review-round-3.md](review-round-3.md).

**Result: nothing serious.** There are six small new findings. All eight small findings of the third review are repaired for the case that was described there. Findings 1, 2, 3, 4 and 6 below are what is left of three of those repairs.

`blood test` picks 204 tests: 199 pass and 5 fail. The 5 failures are in the new file `src/review_round_4_tests.blood`, and each belongs to a finding below. All older tests pass. `tools/check.sh` therefore fails on this branch. `blood check`, `blood lint` and `tools/check-errors.sh` find nothing.

"Test" means confirmed with a test and programs that are not real. "Reading" means that it comes only from the code or a document. Nothing was confirmed on a real Linux network.

## Serious

None.

## Small

| | Where | What goes wrong | Breaks | Confirmed by |
|---|---|---|---|---|
| 1 | `src/homes.blood:144` | When two stops meet, `merged` keeps the name of only one. While `m1` is cut off, an agent stops there ("m1 1"). `m2` has its own stop ("m2 2"). They hear each other, `m1` keeps only "m2 2", and `m2` never hears of "m1 1". The owner lifts the stop on `m2`, and the stop of `m1` ends too. If `m1` hears `m2` only after the `resume`, its stop stays. So the comment "All machines come to the same result, in any order" is not true for three decisions | Design: only the owner lifts a stop. The owner did not know of this one | Test "R4 1 ..." |
| 2 | `src/manage.blood:218` | The name of a stop is the machine and a number, and `uninstall` removes the number. The first stop of `m1`, "m1 1", is lifted, and `m2` remembers that. `m1` is uninstalled, installed again and switched on. It accepts `m2`, and an agent stops on `m1` before `m2` accepts `m1`. This is "m1 1" again. When `m2` is heard, the new stop counts as lifted and ends without the owner. Something by chance in the name would be enough | Design: only the owner lifts a stop | Test "R4 2 ..." |
| 3 | `src/manage.blood:93` and `:217` | `resume` checks the stop of the preview, then writes the log, and then reads again which stop there is. If this machine hears of another stop while the log is written to the disk, `resume` lifts that one, which the preview did not show. The function already gets the mark of the preview and ignores it. The time for this is very short | S3 | Test "R4 3 ..." |
| 4 | `src/system.blood:204` and `:217` | `install` with a program but without its unit first copies the program to `earlier`. When the disk is full, `cp` ends with an error and leaves a part of the file. The way back then moves this part over the program, which was still whole. Installing again repairs it. A copy under another name that gets its final name only when it is complete avoids this | A change without a right way back | Test "R4 4 ..." with a `cp` that stops in the middle |
| 5 | `src/homes.blood:176`, seen in `src/explain.blood:149` | For 45 seconds after a break, `large` is true although no large message came back. That rightly stops the false alarm. But `explain` then lists `large-packets` as a step that passed. If the break changed the way between the machines, for example to one with smaller packets, `explain` says that everything works. A connection that breaks for 15 seconds more often than every 45 seconds never shows `LARGE_PACKETS_LOST` | `explain` must not name a step as passed that was not tested, as finding 9 of the second review | Test "R4 5 ..." |
| 6 | `src/system.blood:220` to `:260`, and `src/commands.blood:154` and `:160` | `connect` now shows a fingerprint, but `on --config FILE` does not: its preview names neither the server nor the authority. If the file changes between the preview and the confirmation, Vas uses the new access without a word, as long as the text of the preview stays the same. Also, `connect` reads the file once for the fingerprint and once more to save it, with a write to the disk between them. Both need somebody who can write to a file that only root should have | S3 | Reading |

None of 1 to 3 gives an agent a right: an agent cannot start `resume`, and cannot choose when machines hear each other. In each case home addresses still have only one holder, because a stop has no part in that.

Notes without a number:

- **The old stop can come back.** A machine that was off since before a `resume` can bring back a stop when another one was lifted since then. `progress.md` says so and calls it the safe side. I agree.
- **The way back is saved when `on` runs.** `off` uses that saved script. A machine that was switched on with an older version does not get the new line that removes the devices of pods, also after an upgrade. There is no release yet, so this matters only for later repairs of `SWITCH_BACK`.
- **`WayBack.go` can now run the way back twice.** All pods of the machine then start again twice. This is slower, and right.

## The eight findings of the third review

| Finding | State | Why |
|---|---|---|
| 1 A stop ends without its own `resume` | Repaired | For the order that was described. See new findings 1 and 2 |
| 2 Preview of `connect` | Repaired | The fingerprint covers authority and token. See new finding 6 |
| 3 The way back still runs when `on` gives up | Repaired | `go` waits for it and runs it again. It also works when the change itself ended well (new test, passes) |
| 4 An address that ServiceLB wrote | Repaired | The version is sent. If the service changed, the answer names it |
| 5 Addresses left after `off` on several machines | Only in the skill | The text is right |
| 6 Preview of `uninstall` | Repaired | It names the group only when Vas made it |
| 7 `install` over a program | Repaired | The earlier program comes back, and the text about the network is right. See new finding 4 |
| 8 The folder in the cause | Repaired | Both folders are named |

## The other changes

- **Addresses of other devices (`busy`, `busy_at`, `left`): right.** Only what a machine saw itself is told, with the time that is left, so the note ends on all machines. A shorter time from outside does not replace a longer one, and a time that is too long is cut to two minutes. When another machine saw the device later, its note replaces the own one, and only that machine tells it from then on. A third machine that hears only the first one can then miss it. That is safe, because every machine asks the home network before it gives or takes an address. (New test, passes.)
- **`LARGE_PACKETS_LOST` after a break: right, with new finding 5.**
- **Devices of pods in `SWITCH_BACK`: right.** The names come from files that only Vas writes, and fit only `vas` and hexadecimal digits. Pods start again before this, so nothing uses the devices any more. After a power cut the folder is empty, and so are the devices.
- **The cache of `kubectl`: right.** All calls go through one function, `uninstall` removes the folder after the last call, and the cache holds descriptions of the interface, no Secret. After `off` the folder stays until `uninstall` or the next start of the machine.

## The changed tests

| Change | Weaker? | Can it hide a fault of Vas? |
|---|---|---|
| `tests/speed.py` loads the module of WireGuard again | Not for the comparison: both start equally, and the limit and the calculation are the same. The measurements after making peers again do not count. The claim is narrower: it is about equal starts | It does not hide work that Vas does too often, because Vas is measured as it is. It no longer shows one real case: after a switch without a restart, the peers of Vas have later numbers than those of Flannel had, and on two processors that can be slower. On x86-64 there is only one run with the equal start |
| `tests/install.py` removes a second, equal rule | Yes, at this one place. It accepts any number of such rules, and shows them | A little. If the way back of Vas makes this more frequent, the test stays green. It cannot hide rules of pods that Vas forgot, because these have the number of their pod and are not equal. Rules that are doubled later still fail the exact comparison at the end |
| `tests/install.py` stops the daily package jobs | No | No. Vas starts no package job. The end still compares all files |
| `tests/machines.py` expects `REPAIR_STOPPED` before the fourth repair | No, stricter | No |
| `tests/agreement.py` does not look at `changed` itself | No | No. Its helper `confirmed` already fails without it |
| `tests/agent.py` waits until all machines know the last decision | No | No. After 30 seconds it still fails |
| `tools/fresh-agent.py` waits for a healthy `doctor` | A little | Only a fault that goes away by itself within the waiting time |
| The version `forgets` loses its name and not the range | Another case | The loss of the range is now only in a quick test of `missing_in`. A machine alone could lose it for real. That is enough |

One thing can make `tests/install.py` red without a fault: if a rule of `portmap` is already there twice in the first picture, `double_rules` can remove that one too, or a later start does not have it. The end then says "rule gone".

## The double rules of portmap

The question: after a power cut during the switch, one or two rules of `portmap` (`CNI-HOSTPORT`) are there twice. Can the way back of Vas cause this, alone or together with k3s?

**Answer: not alone. Together with k3s it can, but k3s very likely needs no Vas for it.**

I read the source that k3s 1.37.4 builds: `rancher/plugins`, version `v1.9.1-k3s1`, in `plugins/meta/portmap` and `pkg/utils/iptables.go`.

**Proven by reading:**

- `portmap` first asks whether a rule is there (`Exists`), and then adds it (`Append` or `Insert`), in two separate calls of `iptables` (`InsertUnique`). There is no lock around both. Two calls of `ADD` at the same time can both find nothing and both add the rule.
- Five rules are shared by all pods and can be doubled in this way: the one in `CNI-HOSTPORT-SETMARK`, the one in `CNI-HOSTPORT-MASQ`, and the jumps from `POSTROUTING`, `PREROUTING` and `OUTPUT`.
- This is possible only while a shared rule is missing. `DEL` never removes these rules, so that is the case until the first pods with a port have started after a start of the machine, and not in a later `off` or `uninstall`.
- The script of Vas calls `portmap` only with `DEL`. `DEL` touches only the chain of one pod and the jump to it, and adds no rule. So the script alone cannot make a double rule. The Blood code of Vas never calls `portmap`.
- In this test each machine has two pods with a port of the machine, both from ServiceLB: one for Traefik and one for `web1`. So two calls of `ADD` at the same time are possible.

**Likely, not proven:**

- That this is what happened. It fits: only the machine that lost power had double rules, on both processors, and only one or two of them. I did not look at the runs. The test prints each double rule. If it is one of the five above, this explanation fits. If it is a rule in a chain `CNI-DN-...`, it is wrong.
- That Vas is not needed. After every start, k3s starts all pods together, also without Vas.
- That Vas can have a part in it. Its way back runs at the start of the machine without an order between it and k3s. It restarts k3s, turns ServiceLB on again and renews up to eight pods at a time. If no pod with a port was there before, the first two calls of `ADD` come close together because of this.
- That it does no harm. The second rule is the same as the first one, so the result for a packet should not change.

**The smallest test on GitHub's machines that decides it,** in two steps:

1. **The cause, without k3s running and without Vas.** In a new network namespace, start the `portmap` of k3s twice at the same time with `ADD`, with two numbers of pods, two ports and a `prevResult`. `CNI_NETNS` is a second, empty namespace. Then count equal lines in `iptables -t nat -S`. Do this 200 times, each time in a new namespace. As a check, do it again with one finished `ADD` before the two: then there must never be a double rule. Any double rule in the first part proves that `portmap` alone does it.
2. **Whether Vas is needed.** One virtual machine with k3s, Flannel, and two services of the type `LoadBalancer`, without Vas. Cut its power 20 times, and count after each start. One double rule proves that k3s does it without Vas. If there is none, do the same 20 times with a power cut during `vas on`. Only a clear difference would show that the way back has a part in it.

Step 1 takes minutes and is enough to know the cause. Only step 2 says whether Vas makes it more frequent. Until then, the comment in `tests/install.py` describes the source rightly, and "can both add one" is the right strength.

## Not checked

- Anything on real Linux, and the runs on GitHub. Whether the numbers in `progress.md` are those of the runs was not looked at.
- `nft` as the other way of `portmap`. It is used only when `iptables` is missing, and the names of the rules in the test are those of `iptables`.
- Whether `iptables` itself can double a rule when two calls meet.
- Findings of earlier reviews again, except where a repair touched them.

## About this review

- The new tests are not blind: I had read the repairs before I wrote them.
- The test for finding 3 makes the other stop arrive exactly while the log is written. It shows that the gap is there, not how often it is hit.
- The test for finding 5 also accepts a repair that names a doubt or fails the step.
- Nothing in `src/` was changed except the new test file.
