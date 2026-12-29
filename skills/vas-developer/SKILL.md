---
name: vas-developer
description: Use when changing, testing, reviewing or releasing the code of Vas, the homelab pod network written in Blood, or when one of its checks or GitHub workflows fails.
---

# Changing Vas

Read `AGENTS.md` first: it has the limits. This skill says where things are and how to prove a change. `docs/design.md` says what Vas must do, and `docs/adr/` why.

## Where things are

| Part | Files in `src/` |
|---|---|
| Pods and the container program (CNI) | `pods`, `main` |
| What the network must look like, and how it is now | `wanted`, `network`, `linux` |
| Changing the network, and taking a change back | `apply`, `takeback`, `probe` |
| Keys, machines and the cluster | `machines`, `access`, `cluster` |
| Home addresses: the rules for holding one, and the work | `holding`, `homes`, `home`, `range`, `services` |
| Tools, explaining and changes | `commands`, `manage`, `status`, `explain`, `checks`, `answer`, `log` |
| Socket, MCP and the running program | `socket`, `agents`, `serve` |
| Installing, switching and changing the version | `system`, `switch`, `wayback`, `release` |

## What must stay true

- **Every change to the network has a way back before it starts.** The timer belongs to systemd and needs only a saved file and standard programs. If it cannot start, the change does not happen.
- **Taking back restores only what Vas changed.** Vas owns one bridge, one tunnel and one firewall table. It never changes the rules of k3s, Docker or the owner.
- **Two machines never hold one address.** `src/holding.blood` holds all the rules for that and is checked as a model. Do not decide about holding an address elsewhere, and read decision 0007 first.
- **Only `src/range.blood` decides which home address is allowed,** whoever asks for it.
- **The owner is user number 0,** as the system reports it for the connection. Nothing in a request can say who is asking.
- **Text from the cluster is untrusted.** Check its form, and pass it to a program as an argument, never as shell text.
- **A private key or token never appears** in an argument, answer, log, report, test result or commit.
- **Every refusal has a fixed code** with a cause and a next step. Changing or removing a code, command, option or JSON field breaks agents, so it needs a new version, as the shared conventions say.

## Making a change

1. Write a test that fails without the change. Tests are in `src/*_tests.blood`.
2. Change the code, and run `blood test FILE` on what you changed.
3. Run `tools/check.sh`. It must exit with 0. It changes no network, so it is safe on any computer.
4. Push the branch. GitHub runs the tests below for the parts you changed.
5. Another agent reviews the change. Never weaken a test to make it pass.

A new error code also goes into `docs/errors.md`. After a change of a tool or command, run `python3 tools/make-docs.py target/vas`, and update `skills/vas-operator/SKILL.md`.

**Never run the tests in `tests/` on your own computer.** They change the network, and refuse to run outside GitHub's machines. On x86-64 they use virtual machines, and on arm64 network namespaces, because those machines have no KVM.

| Test | What it proves |
|---|---|
| `tests/pods.py` | 1,000 pods, stopped calls, and no address used twice or left over |
| `tests/takeback.py` | Every kind of change, made badly and stopped at every moment, takes itself back |
| `tests/machines.py` | Tunnels, accepting machines, new pods without the service, and that nobody at home can read the traffic |
| `tests/homes.py` | Home addresses, a stopped control server, and machines cut off in every combination |
| `tests/power.py` | 100 times without power. It takes hours |
| `tests/agent.py` | What an agent cannot do, and 13 planted faults for `explain` |
| `tests/install.py`, `tests/systems.py` | Install, switch, upgrade, broken upgrade, rollback and uninstall |
| `tests/agreement.py` | What Vas agreed with the other works: signed changes in the cluster, ports, backups, and the real Nekyia that reaches a pod on another machine |
| `tests/official.py` | The official tests of Kubernetes for the network |
| `tests/speed.py` | Speed compared with Flannel over WireGuard, size and memory |
| `tools/fresh-agent.py rehearse` | That the machines for the fresh-agent test can be made, broken and repaired |

`tools/lab.py` makes the machines and `tools/cluster.py` a cluster with Vas on them. When a test fails, it prints the state of every machine.

## Releasing

Only the owner releases, and only the owner has the signing key.

1. All workflows are green on the commit, and the fresh-agent test passed and is saved in `evals/fresh-agent.md`.
2. `VERSION` in `src/main.blood` has the new version.
3. The public key is in `src/release.blood` and in `install.sh`. Both are empty until the first release.
4. On each processor, the owner runs `tools/make-release.sh KEY_FILE FOLDER`, and once more with `--older`.
