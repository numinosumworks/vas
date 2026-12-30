"""Shows that portmap of k3s can add one of its shared rules twice, without Vas and without a running k3s.

Use: sudo python3 tests/portmap.py [ROUNDS], only on a machine that nobody needs. Every round has new network
namespaces, so the network of the machine itself does not change.
"""
import collections
import json
import os
import pathlib
import platform
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from lab import K3S, SHA256, Failed, fetch, sh  # noqa: E402


def add(portmap, space, number):
    """Starts `portmap` for one pod with a port, and does not wait for it."""
    config = {
        "cniVersion": "1.0.0", "name": "test", "type": "portmap", "capabilities": {"portMappings": True},
        "runtimeConfig": {"portMappings": [{"hostPort": 8000 + number, "containerPort": 80, "protocol": "tcp"}]},
        "prevResult": {"cniVersion": "1.0.0", "interfaces": [{"name": "eth0", "sandbox": f"/run/netns/{space}-pod"}], "ips": [{"address": f"10.42.0.{number}/24", "interface": 0}]},
    }
    env = {**os.environ, "CNI_COMMAND": "ADD", "CNI_CONTAINERID": f"pod{number}", "CNI_NETNS": f"/run/netns/{space}-pod", "CNI_IFNAME": "eth0", "CNI_PATH": str(portmap.parent)}
    p = subprocess.Popen(["ip", "netns", "exec", space, str(portmap)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)
    return p, json.dumps(config)


def finish(portmap, space, numbers):
    """Calls `portmap` for these pods at the same time. Returns how many calls had to be made again."""
    started = [add(portmap, space, n) for n in numbers]
    # All wait for their configuration, so they begin at the same moment.
    for p, config in started:
        p.stdin.write(config)
        p.stdin.close()
    met = []
    for n, (p, _) in zip(numbers, started):
        said = p.stdout.read()
        if p.wait(timeout=60) != 0:
            # Both made the same chain. Kubernetes starts such a pod again, so this calls again too.
            if len(numbers) == 1 or "File exists" not in said:
                raise Failed(f"portmap: {said}")
            met.append(n)
    for n in met:
        finish(portmap, space, [n])
    return len(met)


def doubled(portmap, space, is_first_done):
    """The rules that are there twice after two calls at the same time, and how many calls failed first."""
    try:
        for name in (space, f"{space}-pod"):
            sh(["ip", "netns", "add", name])
        if is_first_done:
            finish(portmap, space, [10])
        met = finish(portmap, space, [11, 12])
        rules = [x for x in sh(["ip", "netns", "exec", space, "iptables", "-w", "-t", "nat", "-S"]).splitlines() if x.startswith("-A")]
        if sum("--to-destination 10.42.0.1" in x for x in rules) < 2:
            raise Failed(f"portmap made no rules for the two pods: {rules}")
        return [x for x, n in collections.Counter(rules).items() if n > 1], met
    finally:
        for name in (space, f"{space}-pod"):
            subprocess.run(["ip", "netns", "del", name], stderr=subprocess.DEVNULL)


def main():
    if not os.environ.get("GITHUB_ACTIONS"):
        sys.exit("this test runs only on the machines of GitHub")
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    name = "k3s-arm64" if platform.machine() == "aarch64" else "k3s"
    with tempfile.TemporaryDirectory() as folder:
        k3s = fetch(f"{K3S}/{name}", pathlib.Path(folder) / "k3s", SHA256[name])
        k3s.chmod(0o755)
        # This only unpacks the programs of k3s. It starts nothing.
        sh([str(k3s), "kubectl", "version", "--client"])
        portmap = next(pathlib.Path("/var/lib/rancher/k3s/data").glob("*/bin/portmap"))
        for is_first_done in (False, True):
            what = "after one that was finished" if is_first_done else "in an empty network"
            seen = collections.Counter()
            hit = again = 0
            for i in range(rounds):
                found, met = doubled(portmap, f"pm{i}", is_first_done)
                again += met
                hit += bool(found)
                seen.update(found)
            print(f"two calls at the same time, {what}: a double rule in {hit} of {rounds} rounds, and {again} calls failed first, because the other one made the same chain", flush=True)
            for rule, n in seen.most_common():
                print(f"  {n} times: {rule}", flush=True)
            if is_first_done == (hit > 0):
                raise Failed("this is not what the source of portmap says")
    print(f"PASS portmap alone adds a rule twice, and only while the rule is missing. processor={platform.machine()}")


if __name__ == "__main__":
    main()
