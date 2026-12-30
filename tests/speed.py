"""Compares the speed between pods of two machines with Flannel over WireGuard, and measures the size of Vas.

Flannel is measured before and after Vas on the same machines, because machines of GitHub are not always
equally fast. It runs only on a machine of GitHub.
"""
import json
import os
import pathlib
import statistics
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import start, web  # noqa: E402
from lab import Failed, main, say, sh, until  # noqa: E402

MB = 1_000_000


def inside(m):
    """The start of a command that runs in the network of the pod on this machine."""
    pid = m.run("k3s crictl inspect -o go-template --template '{{.info.pid}}' $(k3s crictl ps -q --name '^c$' | head -1)").strip()
    return f"nsenter -t {pid} -n"


def measure(lab, name):
    """The speed in both directions between two pods, in Mbit/s."""
    a, b = lab.machines
    a.kubectl("apply -f -", input=web(lab.busybox(), []))
    until("the pods run", lambda: a.get("daemonset web")["status"].get("numberReady") == 2, 180, 2)
    address = {p["spec"]["nodeName"]: p["status"]["podIP"] for p in a.get("pods -l app=web")["items"]}

    b.run(f"systemd-run --quiet --collect --unit=speed {inside(b)} iperf3 -s")
    until("iperf3 listens", lambda: "5201" in b.run(f"{inside(b)} ss -Hltn"), 20)
    found = []
    for _ in range(4):
        for way in ("", "-R"):
            said = json.loads(a.run(f"{inside(a)} iperf3 -J -t 10 -O 1 {way} -c {address[b.name]}"))
            found.append(said["end"]["sum_received"]["bits_per_second"] / MB)
    b.run("systemctl stop speed")
    say(f"{name}: {statistics.median(found):.0f} Mbit/s, each time {[round(x) for x in found]}")
    return statistics.median(found)


def other_processors(lab, name, device):
    """Only shown here, and not part of the result. WireGuard works for each peer on one processor, by a
    number that counts up when a peer is made. This makes the peers again, for each combination."""
    found = []
    for machines in (lab.machines, lab.machines[:1], lab.machines):
        for m in machines:
            m.run(f"umask 077; wg showconf {device} > /run/speed.conf; for p in $(wg show {device} peers); do wg set {device} peer $p remove; done; wg addconf {device} /run/speed.conf; rm /run/speed.conf")
        time.sleep(3)
        found.append(measure(lab, f"{name}, peers made again on {len(machines)} machines"))
    return found


def clean(lab):
    for m in lab.machines:
        m.run("systemctl disable --now vas; ip link del vas0; ip link del vas-wg; nft delete table ip vas; rm -rf /etc/cni/net.d /opt/cni/bin /var/lib/vas /run/vas", check=False)
        m.run("sh /usr/local/bin/k3s-uninstall.sh || sh /usr/local/bin/k3s-agent-uninstall.sh", check=False, timeout=300)
    # WireGuard counts its peers from the start of its module, and the number chooses the processor. So
    # each candidate starts with a new module. Boxes share the module of the computer.
    for run in ([m.run for m in lab.machines] if lab.kind == "vm" else [sh]):
        until("WireGuard starts from the beginning", lambda: run("modprobe -r wireguard && ! test -e /sys/module/wireguard && modprobe wireguard && echo done"), 60, 2)


def flannel(lab):
    lab.put_k3s()
    lab.start_k3s("flannel-backend: wireguard-native\ndisable: [traefik, servicelb, metrics-server, local-storage]")
    until("the nodes are ready", lambda: len(lab.ready_nodes()) == 2, 180, 2)
    return measure(lab, "Flannel with WireGuard")


def test(lab):
    program = sys.argv[1]
    first = flannel(lab)
    clean(lab)
    start(lab, program)
    vas = measure(lab, "Vas")
    other_processors(lab, "Vas", "vas-wg")
    size = os.path.getsize(program)
    memory = {}
    for m in lab.machines:
        lines = dict(x.split(":", 1) for x in m.run("cat /proc/$(systemctl show -P MainPID vas)/status").splitlines())
        memory[m.name] = [int(lines[k].split()[0]) * 1024 / MB for k in ("VmRSS", "VmHWM")]
    say(f"the program has {size / MB:.1f} MB, and uses {', '.join(f'{now:.1f} MB (at most {most:.1f}) on {name}' for name, (now, most) in memory.items())}")
    clean(lab)
    second = flannel(lab)
    other_processors(lab, "Flannel with WireGuard", "flannel-wg")
    part = vas / statistics.mean([first, second])
    say(f"Vas has {part:.0%} of the speed of Flannel with WireGuard")
    if part < 0.9:
        raise Failed("Vas is too slow")
    if size >= 20 * MB or any(most >= 30 for _, most in memory.values()):
        raise Failed("Vas is too large")
    say("PASS speed, size and memory")


if __name__ == "__main__":
    main(test, count=2, memory=4096)
