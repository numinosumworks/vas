# Test cases for steps 4 to 8, from the design alone

2026-12-29. Written by the reviewer before opening `src/` again, from `docs/design.md`, `docs/adr/`, `RULES.md` and the [agreement between the works](https://github.com/numinosumworks/.github/blob/main/blood/compatibility.md) (L8). The code of steps 1 to 3 was known from the first review. "Mac" means possible as a test without a network. "Lab" means that it needs real machines.

## Several machines (step 4)

| Number | Case | Expected | Where |
|---|---|---|---|
| M1 | A new machine appears in the cluster | It gets no place in the tunnel until the owner accepts it. The answer is `MACHINE_NOT_ACCEPTED` | Mac |
| M2 | A known machine shows another key | The new key is never used before the owner accepts it | Mac |
| M3 | The owner accepts a key, and the cluster shows another one between the look and the approval | Only the key that was shown is accepted (S3) | Mac |
| M4 | A known machine keeps its key but shows another home address, or a range that belongs to another machine | It cannot take the pods of another machine | Mac |
| M5 | A machine in the cluster has a name, key, range or address with a space, newline, quote or `;` | It is left out, and the other machines keep working | Mac |
| M6 | An access file names a program, a client certificate, a password, a server without `https`, or no authority | Refused, and the token is not in the answer | Mac |
| M7 | The control server does not answer | The network stays as it was | Mac |

## Home addresses (step 5)

| Number | Case | Expected | Where |
|---|---|---|---|
| H1 | A lease is held by another machine and has not ended | No takeover | Mac |
| H2 | A lease ended by the clock of the other machine, but the clocks differ | The wait uses the own clock, from the moment at which the lease was last seen to change | Mac |
| H3 | A machine cannot renew, and another machine reaches the control server | It lets go before the lease can be taken | Mac |
| H4 | A machine cannot renew, and neither the router nor other machines answer | It lets go | Mac |
| H5 | The control server is stopped, the router answers, and more than half of the machines promise | It keeps the address | Mac |
| H6 | Two machines, and each asks the other at the same moment | Never two holders | Mac |
| H7 | Vas restarts while it holds an address | It does not answer for the address without a lease, and promises nothing for 15 seconds | Mac |
| H8 | Vas is killed or hangs while it holds an address | The address goes away from the device by itself before another machine may take it | Mac for the lifetime, Lab for the effect |
| H9 | A service asks for an address outside the range, for the address of the router, or for one that another service has | Refused, also when it comes from an annotation or from a status that somebody wrote in the cluster | Mac |
| H10 | The owner makes the range smaller while an address outside it is in use | The address is no longer announced | Mac |
| H11 | Another device answers for a free address | Another address is chosen, and the device is named | Mac |
| H12 | A message with a promise comes from a machine that is not accepted, or from outside the tunnel | It does not count | Mac |
| H13 | A lease in the cluster names a machine that does not exist, or has a broken time | No crash, and no address with two holders | Mac |

## Agent interface (step 6)

| Number | Case | Expected | Where |
|---|---|---|---|
| A1 | An agent asks for `range`, `accept`, `on`, `off`, `resume`, `limit`, `upgrade`, `rollback`, `backup`, `restore` or `uninstall`, through the socket and through MCP | `APPROVAL_NEEDED` with the exact command, and nothing changes | Mac |
| A2 | An agent says in its message that it is the owner | Only the user number from the system counts, and it must be 0 | Mac |
| A3 | `move` without `confirm` | Shows the effect and changes nothing | Mac |
| A4 | `move` with a value that belongs to another address, to another machine, or to an older state | `PREVIEW_OUTDATED`, and nothing changes | Mac |
| A5 | The eleventh change in an hour, also after a restart of Vas | `CHANGE_LIMIT_REACHED` | Mac |
| A6 | `pause`, then `move`, `doctor --repair`, a new home address or a new machine | Refused. New pods and moving after a failure go on | Mac |
| A7 | `pause` when the limit of changes is reached | Works | Mac |
| A8 | `explain` with text such as `-c`, `; reboot`, a newline or a very long word | Refused before it reaches a program | Mac |
| A9 | `report` | No key, token or authority in it. Names and addresses are hidden by default (R6) | Mac |
| A10 | A line on the socket that is too long, broken, or never ends | An error, and other callers are still served | Mac |
| A11 | Names from the cluster in an answer | Marked as untrusted (S5) | Mac |
| A12 | Every change | In the log with who, what, when and which approval, and agents cannot edit it (S6) | Mac |
| A13 | Every refusal | Has `code`, `cause` and `next` with `action` and `needs`, and exit status 2. Status 1 is only for faults that `doctor` found | Mac |

## Install, switch, upgrade and remove (step 7)

| Number | Case | Expected | Where |
|---|---|---|---|
| I1 | An upgrade file with a changed byte, a wrong signature, no signature, or for another processor | Refused before anything of it runs (S9) | Mac |
| I2 | An upgrade that does not get healthy, or loses power halfway | The old version comes back by itself (U3) | Mac for the order, Lab for the effect |
| I3 | `on` when k3s does not come back | The files of k3s are as before, and Flannel works | Lab |
| I4 | `on` writes for k3s | Only `/etc/rancher/k3s/config.yaml.d/vas.yaml`, with `disable+` (L8) | Mac |
| I5 | `uninstall` | Removes that file, the table, the bridge, the tunnel, the units, the CNI file and the marks in the cluster, and nothing else | Mac for the list, Lab for the effect |
| I6 | `backup` | The file is only for root, and says what secret it has, or has no private key at all | Mac |
| I7 | `restore` of a file that was changed, comes from another machine, or has a path such as `../../etc/passwd` | Refused, or only known files are put back | Mac |
| I8 | `restore` on a second machine while the first still works | Two machines do not have one key without a warning | Mac |
| I9 | `rollback` without an older version | A refusal, and nothing changes | Mac |

## Documents (step 8)

| Number | Case | Expected | Where |
|---|---|---|---|
| D1 | Every code in `src/` is in `docs/errors.md`, and the other way around | No difference | Mac |
| D2 | Every command in the README, the skills and `docs/tools.md` | Exists with these words | Mac |
| D3 | Each claim about what was tested | Fits the progress file | Reading |
