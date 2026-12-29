# 0006. No rules between pods in the first version

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Kubernetes accepts rules for traffic between pods (`NetworkPolicy`) even when nothing enforces them. An owner could then believe that something is blocked when it is not.

## Decision

The first version does not enforce these rules. `status` warns with `RULES_NOT_ENFORCED` when they exist without an effect.

## Options considered

| Option | Good | Bad |
|---|---|---|
| Leave them out, with a warning | A smaller first version, and no false safety | Every pod can reach every other pod |
| Build them now | More complete | Much more work and many more ways to block something by mistake |

## Consequences

- The README says this clearly.
- One of the first tests is whether k3s's own part for these rules works together with Vas.
