# Vas compared with other tools

Measured on 2026-12-30 with [`tests/benchmark.py`](../tests/benchmark.py) in [run 52747512226](https://github.com/numinosumworks/vas/actions/runs/52747512226), with k3s 1.37.4 on Debian 13. The machines were virtual machines with two processors on GitHub's x86-64 computers.

**In short:** Vas is nearly as fast as Flannel with WireGuard, and it needs far less memory than Calico and Cilium. After a power cut, MetalLB moves a home address almost three times as fast as Vas.

## Network between pods

| Network | Encrypted | Speed, compared with Flannel and WireGuard | Memory on the two machines |
|---|---|---|---|
| Flannel, VXLAN | no | 354% | not measured |
| Flannel, WireGuard | yes | 100% | not measured |
| **Vas** | yes | **94%** | **13 and 13 MB** |
| Calico 3.33.1 | yes | 87% | 401 and 623 MB |
| Cilium 1.20.6 | yes | 57% | 402 and 270 MB |

- **Speed is a comparison, not a number of Mbit/s.** GitHub's computers are not equally fast. So each network ran between two measurements of Flannel with WireGuard on the same machines.
- **WireGuard's choice of processor matters a lot.** It ties each connection to one processor, and with two processors this alone changed the speed of one network by about a fifth to almost a half. Every encrypted network was measured with all four combinations, and the table compares the means.
- **Do not read the order as exact.** There is one run with this method, and small differences can be chance.
- **The delay did not separate Vas, Calico and Flannel.** It was between 0.33 and 0.50 ms for all three, and Flannel alone changed by 0.09 ms within one job. Cilium had 0.78 ms, and Flannel 0.50 ms on the same machines.
- **Flannel's memory is missing** because Flannel runs inside k3s.
- **Calico and Cilium do more than Vas,** and part of their memory pays for that. Memory that two processes share is counted twice, and memory that Cilium uses inside the kernel is not counted.

### An earlier, worse number for Vas

The [first run](https://github.com/numinosumworks/vas/actions/runs/52737726598) measured only one processor combination. There, Vas reached 70%, Calico 88% and Cilium 70%. The method was changed after that, for every encrypted network in the same way. In the repeated run, no combination of Vas was that slow. The reason for the 70% was not proven.

## Home address after a power cut

Three machines, and the one that held the address lost power 10 times. The control server kept running. Times are in seconds, as the median and the range.

| Tool | Another machine answers | The app opens |
|---|---|---|
| MetalLB 0.16.2 | 5.7 (5.4 to 6.9) | 7.1 (5.9 to 13.7) |
| **Vas** | **15.5 (12.6 to 18.9)** | **16.2 (13.3 to 20.1)** |
| kube-vip 1.3.3 | 17.5 (15.4 to 20.2) | 18.2 (16.1 to 25.5) |

- **Vas is slower than MetalLB by design.** Vas waits until a lease of 15 seconds has ended, so that two machines never hold one address. The [design](design.md) explains this choice and allows 30 seconds.
- **Two machines never answered at the same time,** with any of the three tools.
- **MetalLB gave the address back** to the first machine each time it returned. So the address moved twice for each power cut. The test did not measure whether the second move interrupts anything.
- **In the first run, all three failed after the first power cut.** The test cut the power before new files were on the disk. Now it writes the disk before each cut, for every tool.

## What was not measured

- Real machines, a real home network and arm64.
- More than two machines for the network, and more than one app.
- The settings that make each tool fastest. Every tool kept its own settings, except for encryption and what the test needs.
- ServiceLB, which comes with k3s. It has no address that moves.
