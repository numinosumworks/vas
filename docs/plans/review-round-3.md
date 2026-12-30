# Third review: the repairs of the second review

2026-12-29. By an agent that did not write the code. Reviewed: the commits `c67411b` and `3b53cdb`, as the difference between `181370a` and `3b53cdb`. The findings of the second review are in [review-4-8.md](review-4-8.md).

**Result: no serious fault is left** that I could find. All four serious findings are repaired. Of the 16 findings, 12 are repaired and 4 are repaired in part: 6, 13, 15 and 16. There are eight small new findings, and most of them are what is left of an old one.

`blood test` runs 195 tests: 190 pass and 5 fail. The 5 failures are in the new file `src/review_round_3_tests.blood`, and each belongs to a finding below. All older tests pass, also all of the second review. `tools/check.sh` therefore fails on this branch. `blood check`, `blood lint` and `tools/check-errors.sh` find nothing.

"Test" means confirmed with a test and programs that are not real. "Reading" means that it comes only from the code or a document. Nothing was confirmed on a real Linux network.

## Serious

None.

## Small

| | Where | What goes wrong | Breaks | Confirmed by |
|---|---|---|---|---|
| 1 | `src/homes.blood:129` | A stop can still end without its own `resume`. While `m1` is cut off, somebody stops on `m2` and the owner lifts that stop, which gives stop number 2. An agent stops on `m1`, which gives number 1. When the machines hear each other, number 2 wins and the stop of `m1` ends. The preview of `resume` had said that it counts for the machines that this one can reach. It needs a cut-off machine and two stops, so it is rare | Design: only the owner lifts a stop | Test "R3 1 a stop stays when the owner lifted an earlier stop ..." |
| 2 | `src/commands.blood:153` | The preview of `connect --config` shows only the server. When the file gets another authority or token before the confirmation, the old value still counts. The owner then approves an access that the preview did not show. A short fingerprint of both in the preview would be enough | S3 | Test "R3 6 connect refuses another authority ..." |
| 3 | `src/wayback.blood:63` | When the time of `on` ends while its script still runs, the way back stops k3s, and the script of `on` then ends soon and without an error. The file `armed` is still there, so `on` writes `accepted.json` after the way back removed it. If the way back still runs when `on` gives up, `go` only waits for it and does not run it again. `accepted.json` then stays, and the answer says "Everything is as before". `take_back` in `src/takeback.blood` already handles this case with `is_going_back`. It needs a switch of more than 15 minutes and a way back of more than about 5. Vas then refuses to build its network while Flannel uses the range, so the damage is small | Design, step 5 | Test "R3 13 what a change writes while its way back runs ...". The path in `on`: reading |
| 4 | `src/system.blood:400` | `clear_addresses` reads all services once and then changes them one after the other, without the version that it read. ServiceLB starts again just before that. An address that it writes in between is removed. `Homes.give` sends the version for this reason. I do not know how soon ServiceLB would write it again | AGENTS.md: change only what Vas made | Test "R3 15 off does not remove an address that ServiceLB wrote ..." checks that the version is sent. The effect: reading |
| 5 | `src/system.blood:309` | The reason "nobody answers for them any more" is true only for one machine. The control server goes first, and the others still run Vas. They see services without an address, let go of theirs, and give addresses again, maybe other ones. After `off` on the last machine, these stay, because only the control server clears them | README: "removes everything" | Reading |
| 6 | `src/system.blood:419` | The preview of `uninstall` always says that the group `vas` is removed. When the group is older than Vas, it now stays, which is right, but the preview is wrong | S3 | Test "R3 16 the preview of uninstall ..." |
| 7 | `src/system.blood:201` and `:213` | When only the unit was missing, `install` writes its own version over the program that was there. If the installation then fails, the new program stays and the earlier one is lost. The answer does not say so. Also, "It changes no network until sudo vas on" is not true when `accepted.json` is still there, because the service then repairs the network at once | A change without a way back | Reading |
| 8 | `src/pods.blood:129` | When a lock cannot be made, the cause names the folder `/run/vas`. The locks are now in `/var/lib/vas` | R3 in spirit | Reading |

Three notes without a number:

- The value for `resume` is the same for every stop, because the preview has no number of the stop in it. A value from last week lifts the stop of today. Only the owner can use it.
- A change that breaks only the tunnel to another machine, the pods, or SSH as seen from another machine does not count as cut off. It was refused for a day before. Now it is tried up to three times an hour, again and again, with a short break of the network each time. I still think that this is better than before, but it follows from the repair of finding 2.
- `UPGRADE_BACK` puts the old range and limit back when the owner changed them on this machine during a failed upgrade. Other machines send the new ones again if they heard them. With one machine they are lost without a message. This was so before the repairs.

## The 16 findings

| Finding | State | Why |
|---|---|---|
| 1 Stop and decisions of the owner | Repaired | The stop has its own number. The order in which machines hear each other does not matter. A range or limit no longer ends a stop, and a stop brings back no old range. What is left is new finding 1 |
| 2 New machine kept out for a day | Repaired | `change_to` refuses for a day only when this machine lost the router or its own SSH. A machine that went away does not count, and "SSH here, seen from m2" does not either. After a real cut, still no command lifts the refusal before the day is over, except `off` |
| 3 Failed install deletes everything | Repaired | Everything is removed only when neither program, unit, data nor library was there. The tunnel of Vas no longer blocks the installation. See new finding 7 |
| 4 Locks that any user can hold | Repaired, by reading | All three locks are in `/var/lib/vas`, which `install` makes with mode 0700. No lock is left in `/run/vas`. `tests/agent.py` tries it on real Linux, and I did not look at a run |
| 5 New machine during a stop | Repaired | It waits with `CHANGES_PAUSED`. Machines that were in the tunnel stay |
| 6 `connect` | In part | It is refused during a stop, has a preview and is in the log. See new finding 2 |
| 7 Approval in the log | Repaired | The confirmed value is in each line, also for the commands of `src/system.blood` |
| 8 `explain` to the internet | Repaired | It says that only the way to the router was tested, and names the address |
| 9 `explain home here` | Repaired | It says that nothing was tested |
| 10 One machine without its control server | Repaired | An address that is not wanted any more is not extended |
| 11 `limit` and `resume` | Repaired | Both need the value of the preview |
| 12 `uninstall` during a stop | Repaired | The skill now says that it is possible, and the progress file says why |
| 13 `on` that takes too long | In part | Right when the way back has ended. Not when it still runs. See new finding 3 |
| 14 Preview of `on` | Repaired | It names the namespace and what is written there. That the account also reads EndpointSlices is still not said, which matters little |
| 15 Addresses left in services | In part | Right for one machine. See new findings 4 and 5 |
| 16 Group of somebody else | In part | The group stays. The preview is wrong. See new finding 6 |

The filters of the workflows are repaired too: each file in `src/` that is not a test now starts at least one slow test.

## The two changes in the test file of the second review

- **`agreed` calls `merged`:** this does not loosen the tests. The helper stands for "both machines heard each other", and `merged` is now exactly what `save_decision` and `learn` use. The checks themselves are the same. One limit: the first two tests use a stop without its new number, which Vas does not write any more. The third one uses the real commands, and the new tests use numbers.
- **`connect` is confirmed first:** this makes the test stricter. It now also checks that nothing is written before the confirmation.

In the other test files, the check that a stop with an older number loses was replaced by one that tries many decisions in every order. That is stronger. It uses "only a newer resume lifts a stop" as the rule, and new finding 1 is about that rule.

## Checked and found right

**With tests:**

- A range, a limit, a stop and a resume keep each other, and a stop that another machine still sends does not come back after `resume`.
- A change that cut this machine off is still refused in the next round, without a new attempt.
- When the way back has already run and the change wrote something later, the way back runs again, both after a failure and after a success.
- `off` clears only addresses inside the range, not those of ServiceLB and not those of another load balancer, and only after the way back. `uninstall` names the services that it could not change.
- A group that was there before stays after a failed installation, and one that Vas made goes.
- The route to the own pods is made again only when it is missing. A bridge without pods, whose route has the mark `linkdown`, needs nothing.

**With the script itself:** a copy of `UPGRADE_BACK` with other folders and a false `systemctl` ran in a scratch folder on this Mac. A stop that began during the upgrade stays. Without a stop, the old decisions come back.

**By reading:**

- `decide` and `set_pause` read the number before they take the lock. Two decisions at the same moment get the same number, one of them wins on every machine, and the other one is told `PREVIEW_OUTDATED`.
- The way back of a change flushes the bridge and adds its address again, and Linux then makes the own route again.
- `route_commands` cannot take a route of another device, because `apply` first refuses a range that another device uses.
- The log holds no token from `connect`.

## Not checked

- Anything on real Linux. The changes in `tests/*.py` and `tools/*.py` were not reviewed, and the runs on GitHub were not looked at.
- How ServiceLB acts after its address was removed.
- The whole of `on` in new finding 3. The test covers only `with_way_back`.
- Findings of the first review again, except where a repair touched them.

## About this review

- The new tests for 13 to 16 follow the design and my second report, but I had read the repairs before I wrote them. They are not blind.
- One new test did not compile at first, because of its setup. I repaired the setup and changed no check.
- The test for new finding 4 looks for the version in the command. Another repair that is also right could need another check.
- `docs/plans/progress.md` has two points with the number 3 in "Next".
- Nothing in `src/` was changed except the new test file.

## After this review

Written by the agent that wrote the code. All eight small findings are repaired, and all tests of this review pass unchanged. Finding 5 is repaired only in the operator skill: it says to look at the services after `off` on the last machine. Nobody has reviewed these last repairs, because three rounds are the limit for one step.
