# Step 2: changes that take themselves back

**Goal:** every change that Vas makes to the network of a machine is put back by systemd when Vas dies or when something no longer answers. See [decision 0003](../adr/0003-changes-take-themselves-back.md).

## Decisions

- **What Vas owns:** the bridge `vas0`, the tunnel `vas-wg`, the firewall table `ip vas`, and the routes over these two devices.
- **What is wanted** is in `/var/lib/vas/wanted.json`. The internal command `vas apply` makes the machine look like it. Later the service calls the same code. A machine can then build its network without the control server.
- **Kinds of change:** the firewall table, the bridge, the tunnel with its other machines, and the routes. Each kind that differs is one change with its own timer. Nothing differs: no change and no timer.
- **Saved state** is in `/var/lib/vas/takeback/`, only for root: `nft`, `ip` and `wg`, in the form that `nft -f`, `ip -force -batch` and `wg syncconf` read.
- **The way back** is `vas-takeback.service`, which only calls these programs. `vas-takeback-wait.service` sleeps for 120 seconds and then starts it. A timer unit of systemd is not good enough, because every `systemctl daemon-reload` starts its count again. The service is also enabled at boot and runs when the file `armed` exists.
- **Order:** save, write `armed`, start the timer, look that it is active, change, check, stop the timer, look that the way back is not running, remove `armed`.
- **A failed check** starts the way back at once, without waiting for the timer.
- **Vas starts and finds `armed`:** its last change was not finished, so it starts the way back first.
- **Taking back touches only what Vas owns.** The table is replaced as a whole, because only Vas writes in it. Permanent addresses on `vas0` are put back. Home addresses there have a lifetime and are left alone.
- **Checks** compare with the state before the change, so something that was already broken does not stop a repair: the router with `arping` and with a connection, other machines with a connection, and the way of the system to each of them. After the review, the pods of the machine and the tunnel to each other machine are checked too, and when nothing answers before a change, the change is not made. The other machines do not look at the way in for SSH yet.
- **Connecting a pod is not a change of this kind.** It adds one cable to the bridge and touches nothing that the machine itself uses. A timer of two minutes for each pod would stop the cluster.

## Tasks

- [x] Build the text of the saved state from the output of `ip -j` and `nft`: tests with recorded output
- [x] Work out the differences between wanted and present state: tests with recorded output
- [x] Refuse a wanted state with a wrong name, address, key or range, before it becomes an argument (S5)
- [x] The order of a change, tested with programs that are not real
- [x] The units of systemd
- [ ] `tests/takeback.py` on GitHub: each kind of change made badly, and Vas stopped by force before and after each program that it calls

## How the test makes a change go wrong

The product has no switch for tests. The test puts its own `ip`, `nft`, `wg` and `systemctl` first in the path of Vas. They count the calls and pass them on. At a chosen call they stop Vas by force, or they also cut off the machine. The way back is started by systemd, which does not look in the folder of the test programs.

## End check

`tests/takeback.py` prints `PASS` on x86-64 and arm64: for each kind of change and each moment, SSH from another device answers again within 180 seconds, and the rules of others are the same as before.
