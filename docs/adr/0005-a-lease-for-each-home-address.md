# 0005. A lease for each home address

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

If two machines answer for the same address, connections break. If none does, the app is gone.

## Decision

One machine holds a lease in Kubernetes for each address. A lease lasts 15 seconds and is renewed every 5 seconds. The design describes when a machine lets go of an address and when it keeps it.

## Options considered

| Option | Good | Bad |
|---|---|---|
| A lease, with strict rules for letting go | One place decides, and everyone can see it | Needs care when the control server is down |
| Every machine calculates the holder | No extra traffic | When machines disagree, several or none can answer |
| One fixed machine | Simplest | Does not survive the failure of that machine |

## Consequences

- Linux does not announce a moved address by itself, so Vas does it with `arping`.
- The rules are first checked as a model on every order of events, before they are built.
