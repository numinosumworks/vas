# 0001. Use the network tools of Linux

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Vas has to change addresses, routes and firewall rules. Blood has no package that talks to the Linux kernel for this (netlink), and cannot make programs for the kernel (eBPF).

## Decision

Traffic goes through bridges, routes, `nftables` and WireGuard of Linux. Vas steers them by calling `ip`, `nft`, `wg` and `arping`. This is an exception to L1.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Call the standard programs | No low-level code, and an agent can repeat every step | Four outside programs |
| Talk to the kernel directly | One program, and faster | A project of its own, because Blood has no package for it |
| eBPF | Fast in very large clusters | Not possible in Blood, and mistakes are hard to find |

## Consequences

- The installation checks that the programs are there, and `PROGRAM_MISSING` names the package.
- Vas has its own bridge, tunnel and firewall table, and never changes those of k3s, Docker or the owner.
