# 0003. Every network change takes itself back

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

A wrong network change can cut off a server, and with it the owner and the agent who could repair it.

## Decision

Before a change, Vas saves the present state and starts a separate Linux timer. The timer puts that state back after two minutes, unless the router, the other machines, the pods and the way in for the owner (SSH) still answer.

## Options considered

| Option | Good | Bad |
|---|---|---|
| A separate timer | Works without a connection, and when Vas has crashed | Each change takes longer |
| Vas checks and goes back itself | Simpler | Does not work when Vas crashes |
| Only a preview | Little work | A preview cannot show that a machine becomes unreachable |

## Consequences

- This is built before everything that changes a network.
- Changes go to one machine at a time.
