<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/vas-disc.svg" alt="Vas mandala: a sealed flask with vessels branching out" width="160">
</p>

# Vas

A small pod network and load balancer for homelab clusters, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: planned.** The [design](docs/design.md) is approved, and the first version is being built. Do not use it yet. It works with k3s first and with [Rubedo](https://github.com/numinosumworks/rubedo) later. The other projects are built first.

## What it will do

Vas gives every pod in a cluster an address and connects them, also between machines. It follows the [Container Network Interface](https://www.cni.dev/), the open standard for this.

It also hands out addresses on your home network. One machine answers for such an address, and another takes over when that machine fails.

The owner chooses which addresses may be used. An agent does the work inside that limit, and Vas itself enforces it.

## Who it is for

One person with a Kubernetes cluster of two to about ten Linux machines, and an AI agent that looks after it.

## Limits

- **For homelabs only.** It is not meant for production or for large clusters.
- **Linux only,** using what Linux already has: bridges, routes, nftables and WireGuard. No eBPF and no BGP.
- **Not needed on one machine.** k3s brings its own network, and Rubedo starts with the standard network plugins.
- **No rules between pods yet.** Vas does not enforce the `NetworkPolicy` rules of your cluster, and warns when they have no effect.
- **A mistake here can cut off a server,** so Vas must be able to undo its own changes.
- **Blood is in early pre-alpha** and changes often.

## Documents

| Document | What it holds |
|---|---|
| [Design](docs/design.md) | What Vas does, how it works and when it is done |
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Vas* is Latin for vessel. A blood vessel carries blood to every part of the body, as this network carries traffic to every pod. For the alchemists, and for Carl Jung, the *vas* is also the vessel in which the change takes place.

Vas is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Rubedo](https://github.com/numinosumworks/rubedo), [Sigillum](https://github.com/numinosumworks/sigillum) and [Rosarium](https://github.com/numinosumworks/rosarium). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
