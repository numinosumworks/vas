# 0002. Work with k3s first

- **Status:** Accepted
- **Date:** 2026-12-29

## Context

Vas was meant for Rubedo with more than one machine, which will take a long time to build. The interface for pod networks (CNI) is an open standard that k3s also uses.

## Decision

The first version replaces the network Flannel and the load balancer ServiceLB of k3s, and is tested with it. Rubedo follows later.

## Options considered

| Option | Good | Bad |
|---|---|---|
| k3s first | Useful much sooner, and tested against a real cluster | The owner of a running cluster has to switch |
| Wait for Rubedo | Only one cluster to support | Nothing to test with for a long time |

## Consequences

- Switching interrupts every app for a short time and gives all pods a new address. The README advises to start a new cluster with Vas.
- A switch that fails goes back to Flannel and ServiceLB by itself.
