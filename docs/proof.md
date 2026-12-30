# Throwaway test

2026-12-29 · **Result: passed on x86-64 and arm64.** The design holds, so the first version can be built.

The program is in [`proof/`](../proof), and the owner removes it. The test is `proof/run.py`. It ran on GitHub in [run 52544649583](https://github.com/numinosumworks/vas/actions/runs/52544649583), at commit `cc46877`, with k3s 1.37.4 on two machines.

| | x86-64 | arm64 |
|---|---|---|
| Kind of machine | Virtual machines with KVM, Debian 13 | Containers with systemd on one kernel, each with its own network namespace |
| Pods of k3s get an address from a Blood program | Yes | Yes |
| Six pods on two machines reach each other, 36 ways | 36 of 36 | 36 of 36 |
| Packets of the tunnel on the cable of machine 2, and how many show the text that the pods sent | 182, none | 182, none |
| The machine is cut off and the program is stopped by force | SSH answers after 120 s | SSH answers after 120 s |
| The same, and the machine also loses power | SSH answers after 11 s | SSH answers after 3 s |

**What the last row does not show:** a restart of Linux clears firewall rules, so the restart repaired the machine and not the timer. A change that is stored on the disk needs a way back that also runs at boot. That is part of [step 2](plans/step-2-taking-changes-back.md).

## Rules between pods

**The part of k3s for `NetworkPolicy` works together with this network.** A rule let only pods with the label `friend` reach two web servers. Four of four allowed ways worked and four of four forbidden ways were closed, on the same machine and between machines. Only rules for incoming traffic were tried.

So Vas warns with `RULES_NOT_ENFORCED` only when this part of k3s is turned off.

## What we learned

- `/dev/kvm` works on GitHub's machines for x86-64, and does not exist on those for arm64.
- With `flannel-backend: none`, k3s reads `/etc/cni/net.d` and `/opt/cni/bin`. Its own `portmap` and `loopback` are in `/var/lib/rancher/k3s/data/cni/`, and links to them work. The test did not open a port of a machine through `portmap`.
- The service `k3s-agent` reports that it has started only when pods have a network. `sudo vas on` must write the settings for pods before it starts k3s again, or it waits forever.

## Attempts

The fourth run passed. The approach never changed. The first three failed because of mistakes in the test or the program:

| Run | What was wrong |
|---|---|
| [1](https://github.com/numinosumworks/vas/actions/runs/52541936869) | The test waited for the start of `k3s-agent`, which waited for the network of the test |
| [2](https://github.com/numinosumworks/vas/actions/runs/52543276588) | The program took the wrong part of the path as the name of a network namespace |
| [3](https://github.com/numinosumworks/vas/actions/runs/52544120909) | The test captured no packets on x86-64, and on arm64 it asked a web server that probably had not started yet |
