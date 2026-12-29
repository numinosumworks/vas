# 0004. Always encrypt between machines

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Pods on different machines talk over the home network, which guests and cheap devices often share.

## Decision

All traffic between machines goes through WireGuard from Linux. There is no setting to turn it off.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Always WireGuard | Encrypted and the same everywhere, and Linux does the encryption | Some speed is lost, and packets are slightly smaller |
| Plain routes | Fastest | Everyone at home can read the traffic |

## Consequences

- Each machine makes its own key, and the private part never leaves it.
- A new machine, or a known one with a new key, waits until the owner accepts it.
