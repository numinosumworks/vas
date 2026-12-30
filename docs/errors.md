# Error codes

Every refusal and every fault has a fixed code, a cause and a next step. The cause says what happened on your machine. `tools/check-errors.sh` compares this list with the code.

## The network

| Code | Meaning | What to do |
|---|---|---|
| `MACHINE_UNREACHABLE` | The tunnel to a machine does not work, or the machine is off | Run `vas explain here MACHINE`. It says whether the machine is off or something stops UDP port 51830 |
| `MACHINE_NOT_ACCEPTED` | A new machine, or a known machine with a new key, waits | The owner compares the key and runs `sudo vas accept MACHINE` on every other machine. A new key that nobody expected can be an attack |
| `MACHINE_NOT_READY` | A machine is in the cluster, but Vas does not run there or has not shared its key yet | The owner checks Vas on that machine: `sudo systemctl status vas` |
| `NETWORK_CHANGED` | A part of the network that Vas made is missing or changed | Vas repairs it by itself. `vas doctor --repair` does it now |
| `POD_NOT_CONNECTED` | The device of a pod is gone, off or not on the bridge | `vas doctor --repair`. When it stays, the pod must start again |
| `FORWARDING_OFF` | Linux does not pass packets on | The owner runs `sudo sysctl -w net.ipv4.ip_forward=1`, and looks for the program or file that turned it off |
| `LARGE_PACKETS_LOST` | Small packets reach a machine and large ones do not | The owner looks for a device between the machines with a smaller packet size (MTU) than 1500 |
| `REPAIR_STOPPED` | Something changed the network of Vas again after three repairs in an hour | Find the other program first. Then run `vas doctor --repair` |
| `CHANGE_TAKEN_BACK` | A change broke a connection, or a new version was not healthy, and it was undone | The cause names the check that failed. Repair that before anyone tries again |
| `RULES_NOT_ENFORCED` | The cluster has rules for traffic between pods, and nothing enforces them | The owner starts k3s without `--disable-network-policy` |
| `PROGRAM_MISSING` | `ip`, `nft`, `wg` or `arping` is not installed | The owner installs the package that the cause names |

## Home addresses

| Code | Meaning | What to do |
|---|---|---|
| `NO_ADDRESS_LEFT` | All addresses of the range are in use, or there is no range yet. Also: all addresses for pods on this machine are in use | Look at `vas addresses`. The owner can set a larger range with `sudo vas range FIRST LAST` |
| `ADDRESS_IN_USE` | A device at home already has an address of the range | The cause names the device. The owner gives it another address, or chooses another range |

## Commands

| Code | Meaning | What to do |
|---|---|---|
| `APPROVAL_NEEDED` | Only the owner can do this | Give the owner the exact command in `next` |
| `PREVIEW_OUTDATED` | The effects are not those of the preview that was confirmed, so nothing changed | Read the new preview, and confirm that one |
| `CHANGES_PAUSED` | The emergency stop is on | The owner runs `sudo vas resume` |
| `CHANGE_LIMIT_REACHED` | Agents made as many changes in this hour as the owner allows | Wait until the time in `until`, or the owner runs `sudo vas limit NUMBER` |
| `NOT_FOUND` | There is no such address, machine, pod or service | Look at `vas status` and `vas addresses` |
| `BAD_INPUT` | A value, a file or an answer is not in the right form | The cause says which one |
| `WRONG_USE`, `UNKNOWN_COMMAND` | The command is written wrongly or does not exist | The cause shows how to use it |
| `NOT_ALLOWED` | You may not use Vas on this machine | The owner adds you to the group: `sudo usermod --append --groups vas USER` |
| `TOO_MANY_CALLS` | Too many calls at the same time | Try again after a moment |
| `REPORT_NOT_SAVED` | The report could not be written into this folder | Run the command in a folder where you may write |

## Vas itself and k3s

| Code | Meaning | What to do |
|---|---|---|
| `SERVER_NOT_RUNNING` | Vas does not answer. Pods keep their network | The owner looks at `sudo systemctl status vas` |
| `NOT_READY` | Something that is needed first is not there yet, or another machine changes its network now | The cause says what is missing. Try again after a minute |
| `PORT_IN_USE` | Another program uses UDP port 51830, 983 or 984, which Vas needs | The cause names the program. The owner stops it or gives it another port. `sudo ss -lunp` shows all of them |
| `CANNOT_LISTEN` | Vas cannot make its socket `/run/vas/vas.sock`, so no command works. Pods keep their network. It is only in the log | The owner looks at the folder `/run/vas` and at `sudo journalctl --unit=vas --lines=50`. Vas tries again every five seconds |
| `CLUSTER_UNREACHABLE` | Vas cannot ask the control server. Pods and home addresses continue | The owner looks whether k3s runs on the machine with the control server |
| `SYSTEM_FAILED` | A program or file of the system failed | The cause names it. Check the free space and the log: `sudo journalctl --unit=vas --lines=50` |

## Installing and changing the version

| Code | Meaning | What to do |
|---|---|---|
| `NOT_INSTALLED` | Vas is not a service of this machine | The owner runs `sudo sh install.sh` |
| `INSTALL_FAILED` | This machine cannot run Vas, or its service did not start | The cause says why |
| `RELEASE_INVALID` | The file is not a release for this machine, is older, or was changed | Download it again. Never install a file that this code refuses |
| `UPGRADE_FAILED` | The version could not be changed | Look at the log: `sudo journalctl --unit=vas --lines=50` |
| `BACKUP_FAILED` | The backup cannot be made, cannot be read, or is from another machine or cluster | The cause says why. Nothing was changed |
| `NO_VERSION_BEFORE` | There is no earlier version to go back to | Nothing to do |
