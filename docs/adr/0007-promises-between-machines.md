# 0007. Promises between machines when the control server is gone

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

The design says that a machine keeps a home address when the router answers and no other machine can take over. A machine cannot know that for sure. Another machine can reach the control server again a moment later, see an old lease, and take the address, while the first one still answers. Two machines then have the same address.

## Decision

The rules of the design stay, with one addition. Machines promise each other an address for 15 seconds, and never promise it to two machines at the same time.

- **Keeping an address without the control server** needs the promises of more than half of the machines, its own included. A machine that reaches the control server gives no such promise. The router must answer too.
- **Taking an address over** needs the promises of at least half of the machines, its own included, and then the lease.
- **A machine that let go** gets the address back only through the lease, never through promises.
- **After a restart** a machine promises nothing for 15 seconds, because it forgot what it promised.

One machine would have to be in both groups, so two machines never hold one address.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Promises between machines | Holds in every order of events in the model | Machines need a way to ask each other |
| Only the rules of the design | Simpler | Two machines can answer for the same address |
| Always let go without the control server | Simplest and safe | A stopped control server takes every home address down |

## Consequences

- `src/holding_tests.blood` checks this with two and three machines, in every order of events, with lost messages and restarts. It also shows that leaving out any single rule leads to two holders. More than three machines were not checked.
- **With two machines,** when the one with the control server loses power, the other lets go of its addresses. It cannot tell a dead machine from a cut cable. Three machines do not have this limit.
- **The machine with the control server** is the last choice to hold an address. When it loses power, the leases are gone with it, and nobody can take its addresses over.
- **A machine that holds nothing** gives up the promise to itself when another machine keeps the address or asks for it with a smaller name. Otherwise two machines that ask at once would wait for each other.
- **A machine that stops completely and continues later,** such as a suspended virtual machine, can answer for an old address for a moment, until it looks at its clock.
- All machines must agree on how many there are. Until the owner has accepted a new machine everywhere, the higher number counts.
