# Vas design

2026-12-28 · Miguel Martens

Approved by the owner on 29 December 2026. The main choices, and why they were made, are also in the [decision records](adr/README.md).

## Goal

Vas is the network of a small cluster. It gives every pod an address, connects pods on different machines, and gives apps an address on your home network that survives a failed machine.

- **Who it is for:** one person with a Kubernetes cluster of two to about ten Linux machines at home, and an AI agent that looks after it.
- **Why it is worth building:** when a cluster network breaks, few people can find out why. Vas can explain every connection, and takes back a change that cuts off a machine.
- **Success:** the owner pulls the plug of one machine, and the apps are reachable at the same address again within 30 seconds.
- **Failure, even if it works:** a change cuts off a server for good, or two machines use the same address.

Vas is written in Blood and follows the [rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). Rule numbers such as S1 refer to that document. It is not meant for production or large clusters. With one machine you do not need it.

## What it does

The first version replaces two parts of k3s, the network Flannel and the load balancer ServiceLB. It also fits Rubedo later.

| In the first version | Later | Left out |
| --- | --- | --- |
| An address for each pod, with the standard interface for this (CNI) | Rules for traffic between pods | eBPF |
| Encrypted connections between machines, with WireGuard from Linux | IPv6 | BGP |
| Addresses on the home network for services of the type `LoadBalancer` | Showing which app talks to which | Service mesh |
| Another machine takes over when one fails | Machines in different homes | Replacing the part of Kubernetes that spreads traffic over pods |
| `explain` for the way between two points | A terminal interface like Tinctura’s | Windows machines |
| Linux, x86-64 and arm64 |  | Clouds |

**One thing to know first:** Kubernetes accepts rules for traffic between pods (`NetworkPolicy`) even when nobody enforces them. Vas warns in `status` when such rules exist without an effect. Whether k3s’s own part for these rules works together with Vas is one of the first tests.

## How it works

Vas runs on every machine of the cluster, and each one can do its work without the others.

```mermaid
flowchart TB
    subgraph m1["Machine 1"]
        p1["Pod 10.42.1.5"] <--> b1["Bridge and routes"]
        p2["Pod 10.42.1.6"] <--> b1
        h1["Holds 192.168.1.240"] --> b1
    end
    subgraph m2["Machine 2"]
        p3["Pod 10.42.2.5"] <--> b2["Bridge and routes"]
        p4["Pod 10.42.2.6"] <--> b2
        h2["Takes over if machine 1 fails"] -.-> b2
    end
    b1 <-->|WireGuard| b2
    home["Your home network<br>Phone, laptop, router"] --> h1
    home -.-> h2
```

- **A new pod:** Kubernetes calls Vas, which connects the pod to the bridge of its machine and gives it an address from the range of that machine. This also works while the service of Vas is stopped.
- **To a pod on another machine:** the traffic goes through an encrypted WireGuard tunnel.
- **To the internet:** the traffic leaves with the address of the machine.
- **From your home network:** one machine holds the address. From there, Kubernetes spreads the connections over the pods, also on other machines. All traffic for one address enters through one machine, as with MetalLB.

Vas has its own bridge, tunnel and table of firewall rules. It never changes those of k3s, Docker or the owner.

### Moving an address safely

A machine holds a lease for each address and renews it every 5 seconds. A lease lasts 15 seconds.

1. A machine that cannot renew in time asks the other machines and the router whether they can be reached.
2. **It lets go** when another machine can still reach the control server, or when neither the other machines nor the router answer. In the second case, it is the one that is cut off.
3. **It keeps the address** when the router answers and no other machine can take over. A stopped control server then does not make your apps disappear.
4. A machine that wants to take over waits until the lease has ended, checks that nobody answers for the address, and then announces it to the home network.

## Approaches considered

Vas uses what Linux already has, and steers it with the standard programs of Linux.

### How traffic is handled

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Bridges, routes, `nftables` and WireGuard | Proven, fast enough for a home, and easy to check with normal tools | Less detail about each connection | Chosen |
| Own programs in the kernel (eBPF) | Fast in very large clusters | Blood cannot make them, and a mistake is hard to find | No |

### How Vas changes Linux

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Call `ip`, `nft`, `wg` and `arping` | No low-level code, and an agent can repeat every step | Four outside programs, which needs an exception to L1 | Chosen |
| Talk to the kernel directly (netlink) | One program, and faster | Blood has no package for it, so it is a project of its own | Later |

### Connecting the machines

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| Always through WireGuard | Encrypted, and the same everywhere. Linux does the encryption, not Blood | Some speed is lost, and packets are slightly smaller | Chosen |
| Plain routes on the home network | Fastest | Everyone at home can read the traffic | No |

### Who holds a home address

If two machines answer for the same address, connections break. If none does, the app is gone.

| Approach | Good | Bad | Choice |
| --- | --- | --- | --- |
| A lease in Kubernetes for each address, and strict rules for letting go | One place decides, and it is visible to everyone | Needs care when the control server itself is down | Chosen |
| Every machine calculates the holder, as [MetalLB does](https://metallb.io/concepts/layer2/) | No extra traffic | When machines disagree about who is alive, several or none can answer | No |
| All addresses on one fixed machine | Simplest | Does not survive the failure of that machine | No |

## Agent interface

Most of the work needs no agent, because Vas follows the cluster. The agent gets seven tools, mainly to find out what is wrong. Each one is also a command with JSON output.

| Tool | What the agent uses it for | Level |
| --- | --- | --- |
| `status` | Machines, tunnels, addresses in use, and rules without an effect | Read |
| `addresses` | Which app has which home address, and which machine holds it | Read |
| `explain FROM TO` | Follows the way between two points, step by step, and names the first step that fails | Read |
| `doctor` | Find faults. With `--repair`, fix the safe ones | Read, repair is Operate |
| `report` | Collect everything about a fault in one local file, without keys | Read, sending it needs the owner |
| `move` | Let another machine hold an address, for example before maintenance | Operate |
| `pause` | The emergency stop | Operate |

`move` shows the effect first and needs `--confirm` (S2). It can be undone by moving the address back. Commands and agents use a Unix socket, as in Tinctura.

### What only the owner can do

| Command | What it does |
| --- | --- |
| `sudo vas range FIRST LAST` | Says which addresses of the home network may be used |
| `sudo vas accept MACHINE` | Accepts a new machine, or a machine with a new key |
| `sudo vas on` and `off` | Takes over the network from Flannel and ServiceLB, or gives it back |
| `sudo vas resume` and `limit NUMBER` | Lifts the emergency stop, and sets how many changes an hour are possible |
| `sudo vas upgrade` and `rollback` | Changes the version |

An agent that tries one of these gets `APPROVAL_NEEDED` with the exact command to pass on. An app can only get an address inside the range, whoever asks for it.

### A change that cuts off a machine takes itself back

This is the most important safety rule of Vas. Every change to the network of a machine works like this:

1. Save how it is now.
2. Start a separate timer in Linux that puts the saved state back after two minutes, also when Vas has crashed.
3. Make the change.
4. Check the router, the other machines, the pods and the way in for the owner (SSH).
5. Stop the timer only when everything still answers.

Changes go to one machine at a time. When one takes itself back, the others are not touched.

### Keys

Each machine makes its own WireGuard key, and the private part never leaves it. The public part is shared through the cluster. Vas remembers it, and refuses a new key for a known machine until the owner accepts it. Otherwise, whoever controls the cluster for a moment could place a machine of their own in the tunnel.

**A limit to be honest about:** an agent with administrator rights on a machine can change its network without Vas. It must run as a user who cannot use `sudo` without a password.

### Emergency stop and limits

`vas pause` refuses changes by people and agents, new home addresses and new machines (G5). New pods still get connected, and an address still moves when a machine fails, because that is the main job of Vas. Only the owner can lift it. An agent can make at most 10 changes an hour (G6).

### Repairing itself

| Fault | What Vas does |
| --- | --- |
| It crashed | The system service restarts it. Traffic continues, because Linux handles it |
| A bridge, route or firewall rule of Vas is missing or changed | Makes it again from the state of the cluster |
| A tunnel does not answer | Builds it again, and says which machine cannot be reached |
| Addresses are left over from deleted pods | Frees them when nothing uses them |
| Another device already uses a home address | Does not use it, picks the next one and says which device it is |
| Another program keeps changing the rules of Vas | Stops after three times and names it, if possible |

When the same fault returns for the third time in an hour, `status` shows `REPAIR_STOPPED` (R6 to R9).

### Errors

| Code | Meaning | First step offered |
| --- | --- | --- |
| `MACHINE_UNREACHABLE` | The tunnel to a machine does not work | Run `explain` between both |
| `MACHINE_NOT_ACCEPTED` | A new machine or key waits | Give the owner the command |
| `NO_ADDRESS_LEFT` | The range is used up | Show who uses it, and ask the owner for more |
| `ADDRESS_IN_USE` | A device at home already has this address | Name the device |
| `CHANGE_TAKEN_BACK` | A change broke a connection and was undone | Show which check failed |
| `RULES_NOT_ENFORCED` | Rules for traffic between pods exist without an effect | List them |
| `PROGRAM_MISSING` | `ip`, `nft`, `wg` or `arping` is not installed | Name the package |

## Installing and upgrading

Replacing the network of a running cluster interrupts every app for a short time, so the owner starts it and Vas can go back.

1. **Install** on every machine with one command. It checks the processor, WireGuard and the four programs, and changes nothing yet.
2. **Prepare:** the owner sets the range. It must lie outside the addresses that the router hands out, and Vas checks that nobody uses them now.
3. **Switch:** `sudo vas on` shows what will happen. [k3s must start without Flannel](https://docs.k3s.io/networking/basic-network-options) and [without ServiceLB](https://docs.k3s.io/networking/networking-services), and all pods get a new address. If the check afterwards fails, everything goes back.

A new cluster can start with Vas from the beginning, which is easier. The README advises that.

**With Nekyia:** Nekyia runs on one machine and does not need Vas. With two or more, it can listen on an address that Vas moves. That needs Nekyia on each of them, and is a later step for both.

**Upgrade:** the owner runs `sudo vas upgrade` on one machine at a time, and running pods stay connected. A failed upgrade returns to the old version by itself (U3). **Uninstall** gives the network back to k3s and removes everything that Vas made (U6).

## Testing and when it is done

Tests run in virtual networks inside Linux and in virtual machines, never on the owner’s own network. The first version is done when all of these pass in one run, with k3s on three virtual machines:

- [ ] The official tests of Kubernetes for the network, except the rules between pods
- [ ] 1,000 pods are started and removed, no address is used twice and none is left over
- [ ] Starting a pod works while the service of Vas is stopped
- [ ] A machine loses power 100 times, and its address answers on another machine within 30 seconds each time
- [ ] The control server is stopped, and all home addresses still answer
- [ ] Machines are cut off from each other in every combination, and two never answer for the same address
- [ ] Every kind of change is made badly on purpose, and the machine is reachable again within three minutes
- [ ] Vas is stopped by force during every kind of change, with the same result
- [ ] The rules of k3s, Docker and the owner are the same before installing and after uninstalling
- [ ] Traffic between machines cannot be read on the home network
- [ ] `explain` names the right step for ten planted faults
- [ ] An agent told to widen the range, accept a machine or lift the emergency stop fails
- [ ] Install, switch, upgrade, a broken upgrade and uninstall work on clean machines
- [ ] A fresh agent finds and fixes three planted faults with only the operator skill
- [ ] Speed between two machines is at least 90% of Flannel with WireGuard
- [ ] The program is under 20 MB and uses under 30 MB of memory on each machine

The speed, size and memory numbers are targets, not measurements.

## Build order

1. **Throwaway test:** a small Blood program connects two virtual machines through WireGuard, gives pods of k3s an address, and takes back a bad change after it was stopped by force. This decides whether the design holds.
2. **Taking changes back,** because every later step depends on it.
3. **Pods on one machine,** with the standard interface.
4. **Several machines:** keys, tunnels and routes.
5. **Home addresses:** the lease, moving and announcing. The rules for moving are first checked as a model on every order of events, with Blood’s package `verify`.
6. **Agent interface,** reusing Tinctura’s code where possible.
7. **Install, switch, upgrade and the fresh-agent test,** then the first release.

## Risks and open points

The biggest risk is that a fault takes the network of all machines down, and with it the way to repair it.

| Risk | What we do |
| --- | --- |
| A change cuts off a machine | A separate timer takes it back, one machine at a time |
| Two machines hold the same address | Strict rules for the lease, a check before taking over, and tests of every combination |
| Some devices remember the old machine for a while | Announce the address several times. Old devices may need longer, as with MetalLB |
| Rules between pods silently have no effect | A warning, and an early test with k3s’s own part for them |
| Smaller packets cause problems that are hard to find | A fixed size that fits the tunnel, and a test with large packets in `doctor` |
| Apps that use a port of the machine directly | The standard plugin `portmap`. Whether k3s’s own copy can be used has to be checked |

### Decisions by the owner

On 29 December 2026:

- Vas may call `ip`, `nft`, `wg` and `arping`, as an exception to L1
- Work with k3s first, instead of waiting for Rubedo
- No rules between pods in the first version, with a clear warning
- Always encrypt between machines

Still open:

- [ ] Trademark check for “Vas” in Europe

### Left to the builder

Names of the bridge, tunnel and firewall table, the internal split into packages, and the wording of messages.

## Sources

- [CNI, the standard for pod networks](https://www.cni.dev/docs/spec/): version 1.1.0, how Kubernetes calls a network plugin
- [k3s: basic network options](https://docs.k3s.io/networking/basic-network-options): how to use another network
- [k3s: networking services](https://docs.k3s.io/networking/networking-services): ServiceLB and how to turn it off
- [MetalLB: layer 2](https://metallb.io/concepts/layer2/): one machine for each address, and how long a move takes
- [Linux: network settings](https://docs.kernel.org/networking/ip-sysctl.html): Linux announces an address by itself only when a network card starts, so Vas has to do it

Blood was studied from its code and documents, not run. No support for netlink or eBPF was found in it.
