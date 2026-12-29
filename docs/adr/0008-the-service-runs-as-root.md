# 0008. The service of Vas runs as root

- **Status:** Proposed
- **Date:** 2026-12-29

## Context

The [agreement between the works](https://github.com/numinosumworks/.github/blob/main/blood/compatibility.md) (L8) gives each work a service with a user of its own. Vas changes devices, routes and firewall rules, enters the network of each pod, and starts timers of systemd that undo a change. Linux allows this only to the administrator, or to a user with the rights `CAP_NET_ADMIN` and `CAP_SYS_ADMIN`. A user with `CAP_SYS_ADMIN` can become the administrator.

## Decision

`vas.service` runs as root. There is no user `vas`, so that nobody believes in a protection that does not exist. The group `vas` exists as in the agreement: it opens the socket for agents, and nothing that is secret.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Run as root | Honest and simple. The way back works with the same rights as the change | A fault in Vas has all rights on the machine |
| A user with the rights for the network and for namespaces | Follows the agreement by name | Gives almost the same power, and starting timers needs more rules in the system |
| Two programs, a small one as root and a large one without rights | Less code has all rights | Much more work, and a second protocol to protect |

## Consequences

- The data folder, the key and the access to the cluster belong to root, with mode `0700` and `0600`. A test in `tests/agent.py` tries to read them as an agent.
- Vas reads everything from the cluster and the network as untrusted, because a fault there would reach root.
- The unit limits what is not needed, such as home folders and memory. Splitting the program stays possible later.
- The agreement needs a note for works that change the system itself. Only the owner can change it.
