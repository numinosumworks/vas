# Review of steps 1 to 3

2026-12-29. By an agent that did not write the code. Reviewed commit: `26dd848`. The cases were written and committed (`97abe27`) before `src/` was opened: [review-1-3-cases.md](review-1-3-cases.md).

**Result: four serious findings, all in step 2.** No way was found in which two living pods get one address under normal use, and no way in which a private key leaves its files.

`blood test` runs 68 tests: 57 pass and 11 fail. The 48 tests that existed all pass. The 11 failures are in `src/review_tests.blood`, and each belongs to a finding below. `tools/check.sh` therefore fails on this branch until they are repaired. `blood lint` finds nothing.

"Test" means confirmed with a test and programs that are not real. "Reading" means that it comes only from the code or a document. Nothing was confirmed on a real Linux network.

## Serious

### 1. One failed change to the firewall or tunnel forbids every later one, for good

- **Where:** `src/takeback.blood:63` and `:122`, `src/apply.blood:33` and `:50`
- **Confirmed by:** test "T9 another change of the same kind is not refused because an earlier one failed"
- **What goes wrong:**
  1. Vas changes the tunnel. The router happens to restart and does not answer for 20 seconds. The change is taken back and stored with `cut: true`.
  2. The mark of a change is a hash of its commands. For the firewall that is always `nft -f /var/lib/vas/table`, and for an existing tunnel always `wg syncconf vas-wg /var/lib/vas/tunnel`. What is in the file does not count.
  3. The owner removes a machine, or accepts a new one. This is another change, but it has the same mark, so it is refused with "the same change ... cut something off before".
- **Effect:** an entry with `cut` never expires by time, and no command clears it. A removed machine keeps its place in the tunnel, a new one never gets in, and a missing firewall table is never made again. `tests/takeback.py:73` hides this, because it deletes `history` before each normal change.
- **Breaks:** design, "Repairing itself": a missing or changed rule is made again. Also the comment in the code, "The same change has the same mark", because different changes have it too.

### 2. When the timer ends during a change, the rest of the change stays and nothing takes it back

- **Where:** `src/takeback.blood:164`, `:127` and `:189`
- **Confirmed by:** test "T11 when the timer ends before the last program of a change, nothing of the change stays"
- **What goes wrong:**
  1. Vas starts the timer and then waits longer than two minutes: it was frozen, the machine was overloaded, or several programs came near their limit of 20 seconds each.
  2. The timer puts everything back and renames `armed` to `taken-back`.
  3. Vas goes on with its next command. It does not look whether the way back already ran.
  4. Vas then sees `taken-back` and starts `vas-takeback.service` again. The unit has `ConditionPathExists=.../armed`, that file is gone, so systemd does nothing and reports success.
  5. Vas answers "was taken back".
- **Effect:** a half change stays, without a timer. If the late command cuts the machine off, it stays cut off until somebody starts Vas or the machine again. This needs a rare delay, but it is the one case that the timer exists for.
- **Breaks:** design, "A change that cuts off a machine takes itself back", steps 2 and 5.

### 3. A device of somebody else with the name `vas0` or `vas-wg` is deleted, and the way back cannot restore it

- **Where:** `src/network.blood:71` and `:144`
- **Confirmed by:** both tests that begin with "T7"
- **What goes wrong:**
  1. The machine has a device `vas0` that is not a bridge, for example a VLAN of the owner.
  2. Vas runs `ip link del vas0` and makes its own bridge.
  3. The saved state for this case is only `link del vas0`. The device of the owner is not in it.
- **Effect:** if that device carried the home address, the machine is cut off, and the timer does not repair it. Reading adds that a *bridge* `vas0` of somebody else is taken over, and its fixed addresses are removed. Those are restored by the way back. The name is unlikely, but the loss is complete.
- **Breaks:** AGENTS.md, "Change only what Vas made itself". Design: "It never changes those of k3s, Docker or the owner". Decision 0003: the timer puts the saved state back.

### 4. Pods and the tunnel are never checked after a change

- **Where:** `src/home.blood:56`
- **Confirmed by:** test "T9 the pods are checked after a change". That the tunnel is not checked comes from reading
- **What goes wrong:** `ways_of` knows the router, the home addresses of other machines, and SSH. A change to the bridge that disconnects every pod, or a tunnel that no longer carries anything, passes the check. Vas then stops the timer and keeps the change.
- **Breaks:** design, step 4: "Check the router, the other machines, the pods and the way in for the owner (SSH)". Decision 0003 names the pods too. The plan of step 2 leaves them out without saying so.

## Small

| | Where | What goes wrong | Breaks | Confirmed by |
|---|---|---|---|---|
| 5 | `src/takeback.blood:179` | Vas looks for `taken-back` first and then asks systemd. If the way back ends between these two, both say no, and Vas answers "done" for a change that is gone. Asking in the other order repairs it. For the firewall, `src/apply.blood:34` then stores the old rules as the right ones, so later runs see no difference (this last part from reading) | Design, step 5 | Test "T11 when the way back ends between the two last looks" |
| 6 | `src/takeback.blood:148`, `:167` | When nothing answered before the change, nothing can be missing afterwards, so the change is kept without any check. The plan chose this so that a repair is possible, but the design says to stop the timer "only when everything still answers". Needs a decision by the owner | Design, step 5 | Test "T10" |
| 7 | `src/home.blood:80` | "SSH on" is a connection of the machine to itself, on port 22. It shows that SSH runs, not that somebody can reach it. A machine with SSH on another port has no such check, and nothing says so. The plan moves the real check to step 4 | Design, step 4 | Reading |
| 8 | `src/takeback.blood:154` | `systemctl start` does nothing for a timer that already ended but was not stopped, and `is-active` still says `active`. The manual of systemd says this about `RemainAfterElapse`. Vas normally stops the timer. It stays when both `is-active` and `stop` fail at `:155` and `:158`, or when somebody starts it by hand. The next change then has no timer. `restart`, or a check for `waiting`, repairs it | Assignment: "If it cannot be started, the change does not happen" | Reading, and the manual |
| 9 | `src/takeback.blood:25` | Each step of the way back ignores errors. That is right for the next steps, but afterwards `armed` is always renamed and Vas says "It was taken back". If `nft -f` fails, nobody knows it and nobody tries again | Design, `CHANGE_TAKEN_BACK` | Reading |
| 10 | `src/network.blood:178` | `ip -j route` writes a route to one address without `/32`. `parse_range` does not accept that, so a VPN route to an address inside the range of the pods is not noticed | S5, and the purpose of `refuse_used_range` | Test "I4 a route to one address" |
| 11 | `src/wanted.blood:98` | A range of pods such as `224.0.0.0/8` is accepted. `is_home_address` looks only at other machines | S5 | Test "I4 a range that no pod can use" |
| 12 | `src/wanted.blood:98` | A range of IPv6 is refused, but the reason does not name IPv6 | Assignment: "Vas says so when the cluster asks for it" | Test "I5" |
| 13 | `src/pods.blood:12`, `:29` | Vas says that it supports versions 0.3.1 and 0.4.0. Version 0.4.0 of the standard asks for `"version": "4"` with each address, and Vas leaves it out | L6, and the plan of step 3 | Test "I6", and the text of version 0.4.0 |
| 14 | `src/pods.blood:210` | `GC` stops at the first pod that cannot be removed. The standard says that a plugin should continue and remove as much as possible | L6 | Reading, and the text of version 1.1.0 |
| 15 | `src/pods.blood:198` | `CHECK` looks only at the address inside the pod. A pod that is no longer on the bridge, or lost its route, passes | Case P12 | Reading |
| 16 | `src/pods.blood:223` | The age of an address comes from the normal clock. When it jumps while a pod is starting, as on a small arm64 machine after a start, the address can be freed too early and later be given again. The moment is very short. A clock that does not jump avoids it | Design: no address is used twice | Reading |
| 17 | `src/home.blood:86` | Each way that does not answer costs up to 8 seconds. With about 14 machines that are off, a good change takes longer than two minutes and is always taken back. `MOST_MACHINES` is 50. Up to ten machines, as in the design, it fits | None within the design | Reading |

## Tests and documents

| Where | What is missing or not right |
|---|---|
| `tests/takeback.py` | No run of it has passed yet, and the progress file says so. The most important claim of step 2 has no proof on a real network |
| `tests/takeback.py:80` | No pod is connected during these tests, so nothing shows that a change and its way back leave pods connected |
| `tests/takeback.py:186` | Only a firewall rule in another table is added in the meantime. A route or an address of somebody else is not tried |
| `tests/takeback.py:167` | After a loss of power only SSH and the file `taken-back` are checked. The network is not compared |
| `tests/pods.py:32` | `files()` ignores a failed `ls`. If the folder is gone, "nothing is left over" passes for the files. Devices are checked properly |
| `.github/workflows/takeback.yml:6`, `pods.yml:6` | Not every file that these tests depend on starts them. `takeback` misses `wanted.blood`, `pods.blood`, `main.blood` and `tools/lab.py`. `pods` misses `linux.blood`, `apply.blood`, `network.blood`, `takeback.blood`, `wanted.blood`, `main.blood` and `tools/lab.py`. A green result can then be about older code |
| `docs/plans/step-2-taking-changes-back.md`, "How the test makes a change go wrong" | "The way back uses full paths" is not true. The unit has names without a path, and systemd looks for them in a fixed list that includes `/usr/local`. The test programs are not in that list, so the test itself is still right |
| `docs/plans/step-3-pods-on-one-machine.md`, "Left over" | It says that `GC` leaves a file younger than a minute alone. The code does that only in `free_left_over`. The standard forbids `ADD` during `GC`, so this does no harm |
| `README.md` | "There is no code yet" is out of date on this branch |
| `docs/proof.md` | Its claims fit what `proof/run.py` checks, and it says itself what the test with a loss of power does not show. `proof/run.py:76` only prints the result for `NetworkPolicy` and does not fail on it, so that claim rests on somebody reading the log |

## Checked and found right

- **Order:** the saved files and `armed` are on the disk before the timer starts, and the timer runs before the first change (T2). A failed start of the timer stops the change.
- **Killed at any single moment,** apart from findings 2 and 5: from reading, either nothing was changed yet, or the timer is running, or the change was already checked.
- **Loss of power:** files are written under another name, synced and renamed. The unit is enabled at boot and runs before k3s.
- **The way back** does not call Vas and goes on after a step that fails (T3, T8). It names only `vas0`, `vas-wg`, table `ip vas` and the devices that were on the bridge. Home addresses with a lifetime stay.
- **A change that was not finished** is taken back before the next one, and one lock covers all of `vas apply` (T12).
- **Addresses:** choosing and writing happen under one lock. The first two and the last address are never given, a full range gives `NO_ADDRESS_LEFT`, and an address stays taken until the device is gone (P2, P3, P4, P6, P8, P11, P13).
- **Text from outside:** programs are started with a list of arguments, never through a shell. Container, interface, namespace, machine name, key, address and range are checked before use. Damaged files give an error or keep their address (I1, I2, I3, I6, I7).
- **Private keys:** they are only in files with mode 0600 and go to `wg` as a path. What `wg` says in an error is never repeated. No key is in the history, an answer or an argument.
- **Workflows:** read-only rights, actions pinned to a commit, and downloads in `tools/lab.py` and for Blood checked with a checksum. The container image `debian:13` is not pinned.

## Not checked

- Everything that needs a real network: T3, T4, T6 and T11 on Linux, P1, P7, P9, P10 and P12. `tests/*.py`, `proof/run.py` and `tools/lab.py` were only read.
- The logs of the GitHub runs that the documents name. Those results are taken from the documents.
- Whether systemd really behaves as in findings 2 and 8. Finding 2 follows from `ConditionPathExists`, and the test imitates that.
- The agreement for rule L8, which is not in this repository.

## About this review

- One expected result of the reviewer was wrong. The test for a cut-off address file (I7, P6) failed at first because the clock of a test begins at 0. The clock is now set forward in that test. No expectation was changed.
- The first run of the existing tests started while the Mac was at pressure level 2 with load 12. The assignment says to wait then. The check and the run were in one command. Later runs waited for a load below 8.
- No tool call was refused. One command was first stopped by a hook that asked for an explanation, and ran after that was given.
