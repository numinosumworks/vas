<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/vas-disc.svg" alt="Vas mandala: a sealed flask with vessels branching out" width="160">
</p>

# Vas

A small pod network and load balancer for homelab clusters, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: not released yet.** The first version is written and is tested on throwaway machines. The [progress file](docs/plans/progress.md) shows every result, also what does not work yet. Do not use it on a cluster that you need. It works with k3s.

## What it does

Vas gives every pod in a cluster an address and connects them, also between machines. It follows the [Container Network Interface](https://www.cni.dev/), the open standard for this.

It also hands out addresses on your home network. One machine answers for such an address, and another takes over when that machine fails.

The owner chooses which addresses may be used. An agent does the work inside that limit, and Vas itself enforces it.

## Who it is for

One person with a Kubernetes cluster of two to about ten Linux machines, and an AI agent that looks after it.

## How it works

- **Pods** get an address from a bridge on their machine. This continues while the service of Vas is stopped.
- **Between machines,** all traffic goes through WireGuard, so nobody on your home network can read it. A new machine takes part only after the owner has accepted its key.
- **An app** gets an address on your home network when its service has the type `LoadBalancer`. When a machine fails, another one takes the address over.
- **Every change to the network has a way back** that starts by itself when something stops answering, also when Vas has crashed or the machine lost power.
- **When something does not work,** `vas explain FROM TO` follows the way step by step and names the first step that fails.

## Installing

Vas needs k3s 1.37 with one control server, and Debian 12 or 13 or Ubuntu 24.04 or 26.04, on x86-64 or arm64. Two machines work, and three are better: with two, home addresses go down when the machine with the control server fails.

There is no release yet, so `install.sh` refuses for now. With a release, the owner does this:

1. **On every machine:** `sudo sh install.sh`. It changes no network.
2. **On the machine with the control server:** choose addresses that your router does not hand out, with `sudo vas range FIRST LAST`. Then run `sudo vas on`.
3. **On each other machine:** copy `/var/lib/vas/access.yaml` from the first one, run `sudo vas on --config FILE`, and delete the copy. It holds a token.
4. **On every machine:** `sudo vas accept MACHINE` for every other one.

**Next to Nekyia:** lift its emergency stop with `sudo nekyia resume` before you run `sudo vas on`. It does not learn the new addresses of pods during a stop. Vas follows the [agreement between the works](https://github.com/numinosumworks/.github/blob/main/blood/compatibility.md).

Commands that change the network show first what will happen. `sudo vas off` gives the network back to k3s, and `sudo vas uninstall` removes everything. `sudo vas backup FOLDER` saves your decisions, without keys and tokens, and `sudo vas restore FOLDER` puts them back.

**Start with a new cluster if you can.** On a running cluster, every pod starts again and gets a new address, so all apps are away for some minutes. For a new cluster, write this into `/etc/rancher/k3s/config.yaml` on the machine with the control server before you install k3s, and then follow the steps above:

```yaml
flannel-backend: none
disable: [servicelb]
```

To let an agent look after it, add its user to the group: `sudo usermod --append --groups vas USER`. That user must not be able to use `sudo` without a password. Then give the agent the [operator skill](skills/vas-operator/SKILL.md).

## Limits

- **For homelabs only.** It is not meant for production or for large clusters.
- **Linux only,** using what Linux already has: bridges, routes, nftables and WireGuard. No eBPF and no BGP.
- **Not needed on one machine.** k3s brings its own network.
- **No rules between pods yet.** Vas does not enforce the `NetworkPolicy` rules of your cluster, and warns when they have no effect.
- **No IPv6 yet,** and only one machine with a control server.
- **A mistake here can cut off a server.** Vas undoes its own changes, but keep another way to reach your machines, such as a screen and keyboard, when you turn it on.
- **Blood is in early pre-alpha** and changes often.

## Documents

| Document | What it holds |
|---|---|
| [Design](docs/design.md) | What Vas does, how it works and when it is done |
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Comparison](docs/benchmark.md) | Speed, memory and power cuts, next to other tools |
| [Tools](docs/tools.md) and [error codes](docs/errors.md) | Every command, and what each code means |
| [Operator skill](skills/vas-operator/SKILL.md) and [developer skill](skills/vas-developer/SKILL.md) | Instructions for agents that run or change Vas |
| [Fresh-agent test](evals/fresh-agent.md) | How an agent that knows nothing about Vas is tested |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Vas* is Latin for vessel. A blood vessel carries blood to every part of the body, as this network carries traffic to every pod. For the alchemists, and for Carl Jung, the *vas* is also the vessel in which the change takes place.

Vas is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Sigillum](https://github.com/numinosumworks/sigillum), [Rosarium](https://github.com/numinosumworks/rosarium), [Circulatio](https://github.com/numinosumworks/circulatio) and [Draconis](https://github.com/numinosumworks/draconis). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
