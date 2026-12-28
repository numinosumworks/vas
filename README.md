<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/social/banner.png" alt="Numinosum Works: software with a shadow" width="100%">
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/numinosumworks/branding/main/works/vas-disc.svg" alt="Vas mandala: a sealed flask with vessels branching out" width="160">
</p>

# Vas

A small pod network and load balancer for homelab clusters, built for AI agents to install, run and repair. Written in [Blood](https://blood-lang.org).

> **Status: planned.** There is no design and no code yet. It is meant for [Rubedo](https://github.com/numinosumworks/rubedo) with more than one machine, so the other projects are built first.

## What it will do

Vas gives every pod in a cluster an address and connects them, also between machines. It follows the [Container Network Interface](https://www.cni.dev/), the open standard for this.

It also hands out addresses on your home network. One machine answers for such an address, and another takes over when that machine fails.

The owner chooses which addresses may be used. An agent does the work inside that limit, and Vas itself enforces it.

## Who it is for

One person with a home server or a few machines, and an AI agent that looks after them.

## Limits

- **For homelabs only.** It is not meant for production or for large clusters.
- **Linux only,** using what Linux already has: bridges, routes, nftables and WireGuard. No eBPF and no BGP.
- **Not needed on one machine.** Rubedo starts with the standard network plugins.
- **A mistake here can cut off a server,** so Vas must be able to undo its own changes.
- **Blood is in early pre-alpha** and changes often.

## Open questions

The design has to answer these first:

- How it changes the network settings of Linux. Blood has no package for that yet. The proposal is to start with the programs `ip`, `nft` and `wg`, which needs an exception to L1
- How it undoes a change by itself when the owner can no longer reach the server
- How the machines agree on who holds an address, and how a machine that is cut off lets go of it
- How the WireGuard keys of the machines are made, exchanged and replaced
- Whether it also works with k3s, besides Rubedo
- Whether rules for traffic between pods come later

## Documents

| Document | What it holds |
|---|---|
| [Decisions](docs/adr/README.md) | Important choices and why they were made |
| [Rules](RULES.md) | The rules this project follows, and its exceptions |
| [AGENTS.md](AGENTS.md) | Instructions for agents working on this project |

## The name

*Vas* is Latin for vessel. A blood vessel carries blood to every part of the body, as this network carries traffic to every pod. For the alchemists, and for Carl Jung, the *vas* is also the vessel in which the change takes place.

Vas is one of the Numinosum Works projects for homelabs, with [Tinctura](https://github.com/numinosumworks/tinctura), [Nekyia](https://github.com/numinosumworks/nekyia), [Rubedo](https://github.com/numinosumworks/rubedo), [Sigillum](https://github.com/numinosumworks/sigillum) and [Rosarium](https://github.com/numinosumworks/rosarium). Each one works on its own.

## Licence

[Apache-2.0](LICENSE)

Questions: [hello@numinosum.works](mailto:hello@numinosum.works)
