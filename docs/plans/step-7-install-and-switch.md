# Step 7: install, switch, upgrade, uninstall

**Goal:** the owner puts Vas in the place of Flannel and ServiceLB, changes its version and removes it again. Whatever goes wrong, the network comes back by itself.

## Decisions

- **One way back for each long change.** A script with only standard programs is saved first, and a systemd timer starts it after some minutes. The same script runs for `vas off`, after a failed check, when Vas is stopped by force, and after the machine lost power. So one test proves the same code for all of them.
- **`install`** puts the program and the service in their place. The service runs, and changes no network before `sudo vas on`.
- **`on` starts at the machine with the control server.** k3s decides there for all machines whether there is a Flannel. It writes `/etc/rancher/k3s/config.yaml.d/vas.yaml` and never changes a file of the owner.
- **Other machines** need the access that the first one wrote: `sudo vas on --config FILE`. That is the same form of file as in `connect --config`.
- **Pods get a new address** because their sandbox is made again. The pod itself stays, so nothing in the cluster is deleted. Apps get 30 seconds to stop.
- **Leftovers of Flannel** are removed: its two devices, its addresses and its two chains in the firewall. k3s makes them again when Vas goes.
- **The check afterwards:** what answered before still answers, and the pods of this machine run with an address from Vas.
- **`upgrade`** takes a file with a checked signature, as Nekyia does. The new version must answer within a minute and be as healthy as the one before. The decisions of the owner are copied first and come back with the old version.
- **`uninstall`** goes back to Flannel first and removes everything that Vas made, also its data.

## Limits

- One machine with a control server. With more, `on` refuses.
- When `on` fails on another machine after the first one has switched, that machine has no network for new pods until `on` works there, or `off` ran on the first. Flannel exists for all machines or for none.

## Tasks

- [x] The way back, with the units
- [x] Releases and `install.sh`
- [x] `on` and `off`
- [x] `upgrade`, `rollback` and `uninstall`
- [ ] `tests/install.py` on GitHub, on the four supported systems for the parts without a cluster

## End check

`tests/install.py` prints `PASS` for: the rules of k3s, Docker and the owner are the same before and after, a switch that is stopped by force goes back, a broken upgrade goes back while pods stay connected, and nothing is left after `uninstall`.
