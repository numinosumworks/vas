# Step 3: pods on one machine

**Goal:** Kubernetes calls Vas for every pod, and each pod gets an address that nobody else has, also while the service of Vas is stopped.

## Facts that were checked

From [the throwaway test](../proof.md): k3s reads `/etc/cni/net.d` and `/opt/cni/bin` with `flannel-backend: none`, and its `portmap` and `loopback` can be linked from `/var/lib/rancher/k3s/data/cni/`. `CNI_NETNS` is a path such as `/var/run/netns/cni-…`.

## Decisions

- **One program:** `/opt/cni/bin/vas` is a link to Vas. When `CNI_COMMAND` is set, Vas speaks the standard interface: `ADD`, `DEL`, `CHECK`, `GC`, `STATUS` and `VERSION`, version 1.1.0 and older ones back to 0.3.1.
- **No service needed:** the range comes from `/var/lib/vas/wanted.json`.
- **Addresses in use** are files in `/run/vas/pods/`, one for each address, with the pod and its device. A lock lets one call at a time choose an address. `/run` is empty after a restart of the machine, and so are the pods.
- **Choosing:** the address after the last one that was given, so a freed address rests as long as possible. The first two addresses and the last one are never given to a pod.
- **When `ADD` fails in the middle,** it removes the device and the file again. `DEL` works any number of times, also when the pod or its network namespace is gone.
- **Left over:** `GC` from Kubernetes and the service both free an address when its device is gone. The service leaves a file alone that is younger than a minute, because its pod may just be starting. During `GC` no pod starts.
- **Names of devices:** `vas` and eleven characters of a hash of the pod and its interface, so two pods never get the same name.
- **Input from outside (S5):** the identity of the container, the path of the namespace and the name of the interface are checked before they become an argument.
- **Connecting a pod has no timer of its own,** see [step 2](step-2-taking-changes-back.md).

## Tasks

- [x] Choose an address: none twice, none left over, a full range gives `NO_ADDRESS_LEFT`
- [x] Refuse input in a wrong form
- [x] `ADD`, `DEL`, `CHECK`, `GC`, `STATUS`, `VERSION`, with programs that are not real
- [ ] Put a missing bridge back with all its pods
- [x] `tests/pods.py` on GitHub: 1,000 pods with k3s, and many calls at the same time

## End check

`tests/pods.py` prints `PASS` on x86-64 and arm64: 1,000 pods came and went while the service was stopped, no address was used twice at the same time, and no file, device or address is left over.
