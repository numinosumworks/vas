# Step 1: throwaway test

**Question:** can a small Blood program connect machines through WireGuard, give the pods of k3s an address, and make a change that takes itself back after the program was stopped by force?

## Decisions

- The program is in `proof/`, outside the product, and shares no code with it.
- It calls `ip`, `nft` and `wg`, never through a shell.
- The timer is a unit of systemd that calls only `nft` with a saved file.
- Pods reach the network through a bridge. k3s starts with `flannel-backend: none`.
- `tools/lab.py` makes the machines: virtual ones with KVM on x86-64, containers with systemd on arm64.

## Tasks

- [x] The machines, on GitHub
- [x] The program: key, bridge, tunnel, the standard interface for pods (CNI), a change that cuts off the machine
- [x] `proof/run.py`: pods on two machines reach each other, only encrypted packets are on the home network
- [x] The change, stopped by force, and the time until the machine answers again
- [x] `NetworkPolicy` with the part of k3s
- [x] `docs/proof.md`

## End check

`sudo python3 proof/run.py target/proof` prints `PASS` on x86-64 and arm64.
