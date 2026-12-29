# Step 4: several machines

**Goal:** pods on three machines reach each other through the tunnel, and a machine with a new key waits for the owner.

## Decisions

- **The service** `vas serve` reads the machines from the cluster every few seconds, writes `/var/lib/vas/wanted.json`, and calls the code of [step 2](step-2-taking-changes-back.md). When the cluster does not answer, the last saved state stays.
- **Access to the cluster** is a file that only root can read, with the address of the cluster, its certificate authority and a token. It works as in Nekyia, `src/follow.blood`, commit `3031ece`.
- **`sudo vas connect --config FILE`** takes this access from a file in the form that `kubectl` uses. It accepts only a token:
  - A file that names a program to run, a password, a client certificate or a path to another file is refused. Vas never runs a program because a file says so.
  - A server without `https`, a missing certificate authority and `insecure-skip-tls-verify` are refused.
  - Nobody but its user may read the file, and a link to another file is refused. Blood does not say who owns a file, so Vas cannot check that.
  - The token never appears in an answer, a log or a report.
- **The rights of the account:** read machines, services and their endpoints. It can write only in the namespace of Vas, and it cannot read a Secret.
- **The public key** of a machine is in a ConfigMap with the name of that machine, in the namespace `vas-system`. A mark on the machine itself would need the right to change every machine of the cluster. The private key stays in `/var/lib/vas/key`.
- **Accepted keys** are stored on each machine and not in the cluster. A key that differs from the accepted one is never used, and `status` shows `MACHINE_NOT_ACCEPTED`. The old key of that machine stays in use until the owner decides.
- **Everything from the cluster is untrusted (S5).** `check_wanted` from step 2 looks at each name, address, range and key. One wrong machine is left out and named, and the others keep working.
- **One machine at a time:** a lease in the cluster says which machine may change its network now. Repairs of what Vas already had do not wait for it, because the cluster may be gone.

## Open

The owner approved an agreement between the works (rule L8), and it may say more about `connect --config`. Its text could not be read yet, see [the progress file](progress.md). The decisions above follow the message of the owner and Nekyia, and are easy to change.

## Tasks

- [x] Read the access file and refuse everything but a token
- [x] Read machines from the cluster and make the wanted state
- [x] Accept a machine, and refuse a new key of a known machine
- [x] The service, with the lease for changes
- [x] The other machines look at the way in for SSH during a change, over UDP port 984 through the tunnel
- [x] `tests/machines.py` on GitHub, with three machines

## End check

`tests/machines.py` prints `PASS` on x86-64 and arm64: pods on three machines reach each other in every direction, nothing readable is on the home network, a machine with a new key gets no traffic until the owner accepts it, and `connect --config` refuses each file that is not a plain token.
