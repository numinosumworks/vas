# Step 5: home addresses

**Goal:** a service of the type `LoadBalancer` gets an address on the home network, one machine answers for it, and another one takes over within 30 seconds. Two machines never answer for the same address. See decisions [0005](../adr/0005-a-lease-for-each-home-address.md) and [0007](../adr/0007-promises-between-machines.md).

## Decisions

- **Two tasks in one service.** A change of the network can take minutes, and a lease must be renewed every 5 seconds. So holding addresses runs beside the rounds of step 4.
- **The rules are pure code** in `src/holding.blood`. A simulation runs several machines with it, with other clocks, lost messages, cuts and restarts.
- **Times:** a lease lasts 15 seconds for the others and 13 seconds for its holder, both by the own clock of each machine. The holder counts from before it asked, the others from after they saw it.
- **The address** is a `/32` on `vas0` with an end. Linux removes it by itself when Vas hangs or is stopped. It is renewed together with the lease.
- **Announcing:** `arping -U`, five times in the first seconds and then every 30 seconds.
- **Machines talk over UDP port 983**, only through the tunnel. The firewall table of Vas drops this port from anywhere else, also from pods. WireGuard proves which machine sends.
- **The range of the owner** is on the machines and not in the cluster. Machines tell each other the newest one. Whoever controls the cluster cannot widen it.
- **Which address a service gets** is in the status of the service, where Kubernetes expects it. One machine at a time decides, with a lease. A service can ask for one with `spec.loadBalancerIP`.
- **Order of taking over:** each address has its own order of machines, 3 seconds apart, so that they do not ask for the same promises at the same time.
- **`externalTrafficPolicy: Local`:** only a machine with a ready pod takes the address.
- **Port 7946 or a node port is not needed,** because kube-proxy already forwards an address in the status of a service.

## Tasks

- [x] The rules of holding, with the simulation
- [x] Services, slices and leases from the cluster, and which address each service gets
- [x] Messages between machines, with the newest range, and the rules of the firewall for them
- [x] The loop: renew, ask, probe, take, announce, let go
- [x] `vas range FIRST LAST` with a preview
- [x] `tests/homes.py` on GitHub: moving, a stopped control server, cuts in every combination, a device that already has an address
- [ ] `tests/power.py` on GitHub: 100 times without power

## End check

`tests/homes.py` and `tests/power.py` print `PASS` on x86-64 and arm64. A listener on the home network sees at most one machine for each address at any time.
