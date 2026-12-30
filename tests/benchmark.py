"""Compares Vas with other networks and load balancers for Kubernetes. It only measures, and has no limit to pass.

    benchmark.py PROGRAM network vas|flannel-vxlan|calico|cilium
    benchmark.py PROGRAM home vas|metallb|kube-vip

`network` measures speed, delay and memory between pods of two machines. Flannel with WireGuard is measured
before and after on the same machines, because machines of GitHub are not equally fast.
WireGuard works for each partner on one processor, which it chooses by a number. So every network that
encrypts is measured with all four combinations, and the result compares the means.
`home` measures how long a home address is gone when the machine that holds it loses power.
Every candidate has the settings that it comes with, except what the lab needs and encryption.
It runs only on a machine of GitHub, see .github/workflows/benchmark.yml.
"""
import base64
import json
import pathlib
import re
import statistics
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import Watch, given, opens, set_range, start, web  # noqa: E402
from lab import Failed, fetch, main, say, until  # noqa: E402
from speed import inside, measure, other_processors  # noqa: E402

PROGRAM, KIND, NAME = sys.argv[1:]
CALICO = ("https://raw.githubusercontent.com/projectcalico/calico/v3.33.1/manifests/calico.yaml", "3368e62807b949438842e31f46c9b6df741731b4c755d0a622dd062b2cb20495")
CILIUM = ("https://helm.cilium.io/cilium-1.20.6.tgz", "f7039072dc5b78e038aa6327deb37f6e74f9a0a659b9a2113e9616aab750d46a")
METALLB = ("https://raw.githubusercontent.com/metallb/metallb/v0.16.2/config/manifests/metallb-native.yaml", "e5f7c268f114c446dc60aaad71b7cabf861f637743e033e354d7d48592807c6d")
KUBE_VIP = "ghcr.io/kube-vip/kube-vip:v1.3.3"
WITHOUT = "disable: [traefik, servicelb, metrics-server, local-storage]"
ADDRESS = "192.168.77.240"
CUTS = 10


def pods_run(lab):
    """Whether every pod of the cluster is ready."""
    pods = [p for p in lab.machines[0].get("pods -A")["items"] if p["status"]["phase"] not in ("Succeeded", "Failed")]
    return pods and all(any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", [])) for p in pods)


def k3s(lab, settings):
    lab.put_k3s()
    lab.start_k3s(f"{settings}\n{WITHOUT}")


def ready(lab):
    until("the nodes are ready", lambda: len(lab.ready_nodes()) == len(lab.machines), 900, 3)
    until("every pod is ready", lambda: pods_run(lab), 900, 3)


def calico(lab):
    k3s(lab, "flannel-backend: none\ndisable-network-policy: true")
    text = fetch(CALICO[0], lab.work / "calico.yaml", CALICO[1]).read_text()
    # As the documents of Calico say for a cluster with other addresses.
    text, count = re.subn(r'# - name: CALICO_IPV4POOL_CIDR\n( *)#   value: "192.168.0.0/16"', r'- name: CALICO_IPV4POOL_CIDR\n\1  value: "10.42.0.0/16"', text)
    if count != 1:
        raise Failed("the manifest of Calico has no place for the addresses")
    server = lab.machines[0]
    server.kubectl("create -f -", input=text)
    ready(lab)
    patch = json.dumps({"spec": {"wireguardEnabled": True}})
    until("Calico encrypts", lambda: server.kubectl(f"patch felixconfigurations.crd.projectcalico.org default --type=merge -p '{patch}'"), 60, 2)


def cilium(lab):
    k3s(lab, "flannel-backend: none\ndisable-network-policy: true")
    chart = fetch(CILIUM[0], lab.work / "cilium.tgz", CILIUM[1]).read_bytes()
    # One operator is enough for two machines, and two would only use more memory.
    values = {"encryption": {"enabled": True, "type": "wireguard"}, "operator": {"replicas": 1}, "ipam": {"operator": {"clusterPoolIPv4PodCIDRList": ["10.42.0.0/16"]}}}
    lab.machines[0].kubectl("create -f -", input=json.dumps({"apiVersion": "helm.cattle.io/v1", "kind": "HelmChart", "metadata": {"name": "cilium", "namespace": "kube-system"},
                            "spec": {"bootstrap": True, "targetNamespace": "kube-system", "chartContent": base64.b64encode(chart).decode(), "valuesContent": json.dumps(values)}}))
    ready(lab)


def encrypted(m):
    """The bytes that WireGuard sent and received on this machine."""
    return sum(int(x) for line in m.run("wg show all transfer").splitlines() for x in line.split()[2:])


def delay(lab):
    """The usual time for a small packet there and back between two pods, in milliseconds."""
    a, b = lab.machines
    address = next(p["status"]["podIP"] for p in a.get("pods -l app=web")["items"] if p["spec"]["nodeName"] == b.name)
    said = a.run(f"{inside(a)} ping -c 1000 -i 0.01 {address}")
    return statistics.median(float(x) for x in re.findall(r"time=([\d.]+) ms", said))


def memory(m):
    """The memory of each program of the network, in MB. A page that two processes share counts twice."""
    script = r"""for p in /proc/[0-9]*; do
        if grep -q kubepods $p/cgroup 2>/dev/null || [ "$(cat $p/comm 2>/dev/null)" = vas ]; then
            echo "$(cat $p/comm) $(awk '/^VmRSS/ {print $2}' $p/status)"; fi; done"""
    found = {}
    for line in m.run(script).splitlines():
        *name, size = line.split()
        if size.isdigit() and name and name[0] not in ("pause", "coredns", "httpd", "sh"):
            found[" ".join(name)] = found.get(" ".join(name), 0) + int(size) * 1024 / 1_000_000
    return found


def everything(lab, name, is_encrypted):
    """Speed and delay, and whether the traffic was encrypted as it should be."""
    if is_encrypted:
        until("WireGuard has a partner", lambda: all(m.run("wg show all peers").strip() for m in lab.machines), 120, 2)
        time.sleep(10)
    before = encrypted(lab.machines[0])
    speeds = [measure(lab, name)]
    if is_encrypted:
        speeds += other_processors(lab, name, lab.machines[0].run("wg show interfaces").strip())
    through = (encrypted(lab.machines[0]) - before) / 1_000_000
    if is_encrypted != (through > 100):
        raise Failed(f"{name}: {through:.0f} MB went through WireGuard")
    wait = delay(lab)
    say(f"{name}: {wait:.3f} ms there and back, {through:.0f} MB went through WireGuard")
    return speeds, wait


def empty(lab):
    """Removes the cluster and starts the machines again, so that nothing of a candidate stays in the kernel."""
    for m in lab.machines:
        m.run("systemctl disable --now vas", check=False)
        m.run("sh /usr/local/bin/k3s-uninstall.sh || sh /usr/local/bin/k3s-agent-uninstall.sh", check=False, timeout=300)
        m.run("rm -rf /etc/cni /opt/cni /var/lib/cni /var/lib/vas /var/lib/calico /var/run/calico /var/lib/cilium; sync", check=False)
        m.kill()
        m.start()
    for m in lab.machines:
        until(f"{m.name} is up", m.is_up, 300, 1)


def network(lab):
    def reference():
        k3s(lab, "flannel-backend: wireguard-native")
        ready(lab)
        return everything(lab, "Flannel with WireGuard", True)
    first = reference()
    empty(lab)
    if NAME == "vas":
        start(lab, PROGRAM)
    elif NAME == "flannel-vxlan":
        k3s(lab, "flannel-backend: vxlan")
        ready(lab)
    else:
        {"calico": calico, "cilium": cilium}[NAME](lab)
    speeds, wait = everything(lab, NAME, NAME != "flannel-vxlan")
    used = {m.name: memory(m) for m in lab.machines}
    say(f"memory in MB: {({n: {k: round(v, 1) for k, v in u.items()} for n, u in used.items()})}")
    empty(lab)
    second = reference()
    usual, usual_wait = statistics.mean(first[0] + second[0]), statistics.mean([first[1], second[1]])
    return {"mbit": [round(x) for x in speeds], "of_flannel_wireguard": round(statistics.mean(speeds) / usual, 2),
            "flannel_wireguard_mbit": [[round(x) for x in found[0]] for found in (first, second)],
            "delay_ms": wait, "flannel_wireguard_delay_ms": round(usual_wait, 3), "memory_mb": {n: round(sum(u.values()), 1) for n, u in used.items()}}


def metallb(lab):
    k3s(lab, "")
    server = lab.machines[0]
    server.kubectl("create -f -", input=fetch(METALLB[0], lab.work / "metallb.yaml", METALLB[1]).read_text())
    ready(lab)
    api, where = "metallb.io/v1beta1", {"namespace": "metallb-system", "name": "home"}
    others = [{"matchLabels": {"kubernetes.io/hostname": m.name}} for m in lab.machines[1:]]
    items = [{"apiVersion": api, "kind": "IPAddressPool", "metadata": where, "spec": {"addresses": [f"{ADDRESS}/32"]}},
             {"apiVersion": api, "kind": "L2Advertisement", "metadata": where, "spec": {"ipAddressPools": ["home"], "nodeSelectors": others}}]
    until("MetalLB takes its settings", lambda: server.kubectl("apply -f -", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": items})), 120, 3)


def kube_vip(lab):
    k3s(lab, "")
    server = lab.machines[0]
    until("the nodes are ready", lambda: len(lab.ready_nodes()) == len(lab.machines), 180, 2)
    server.run(f"k3s ctr images pull {KUBE_VIP}", timeout=300)
    make = f"k3s ctr run --rm --net-host {KUBE_VIP} make /kube-vip manifest"
    text = server.run(f"{make} daemonset --interface eth0 --inCluster --services --arp --servicesElection")
    print(text, flush=True)
    # Only in this cluster, which ends with the test.
    server.kubectl("create serviceaccount kube-vip -n kube-system")
    server.kubectl("create clusterrolebinding kube-vip --clusterrole=cluster-admin --serviceaccount=kube-system:kube-vip")
    server.kubectl("apply -f -", input=text)
    names = [m.name for m in lab.machines[1:]]
    rule = {"nodeSelectorTerms": [{"matchExpressions": [{"key": "kubernetes.io/hostname", "operator": "In", "values": names}]}]}
    affinity = {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": rule}}
    found = [d["metadata"]["name"] for d in server.get("daemonsets -n kube-system")["items"] if "kube-vip" in d["metadata"]["name"]]
    server.kubectl(f"patch daemonset {found[0]} -n kube-system --type=merge -p '{json.dumps({'spec': {'template': {'spec': {'affinity': affinity}}}})}'")
    ready(lab)


def home(lab):
    """Only the two machines without the control server may hold the address, as Vas does it by itself."""
    server = lab.machines[0]
    if NAME == "vas":
        start(lab, PROGRAM)
        if not set_range(server, ADDRESS, ADDRESS)["ok"]:
            raise Failed("the range is refused")
    else:
        {"metallb": metallb, "kube-vip": kube_vip}[NAME](lab)
    server.kubectl("apply -f -", input=web(lab.busybox(), ["web1"]))
    if NAME == "kube-vip":
        server.kubectl(f"annotate service web1 kube-vip.io/loadbalancerIPs={ADDRESS}")
    until("the service has an address", lambda: given(server, ["web1"]).get("web1") == ADDRESS, 120)
    watch = Watch(lab, [ADDRESS])
    until("the phone opens the app", lambda: opens(lab, ADDRESS), 120)
    until("the watcher saw who holds it", lambda: watch.holder(ADDRESS)[0], 30)
    took, opened = [], []
    for n in range(1, CUTS + 1):
        name = watch.holder(ADDRESS)[0]
        victim = next(m for m in lab.machines if m.name == name)
        if victim is server:
            raise Failed("the machine with the control server holds the address")
        # An image that was unpacked a moment ago is not on the disk yet, and its programs would be empty after the cut.
        for m in lab.machines:
            m.run("sync", timeout=300)
        begin = time.time()
        victim.kill()
        until(f"{n}: another machine answers", lambda: watch.holder(ADDRESS, begin)[0] not in ("", name), 300, 0.2)
        took.append(min(s["time"] for s in watch.lines(begin) if s["found"][ADDRESS] and victim.mac not in s["found"][ADDRESS]) - begin)
        until(f"{n}: the phone opens the app", lambda: opens(lab, ADDRESS), 300, 0.2)
        opened.append(time.time() - begin)
        say(f"{n}: {name} lost power, {watch.holder(ADDRESS)[0]} answers after {took[-1]:.1f} s, the app opens after {opened[-1]:.1f} s")
        victim.start()
        until(f"{name} is up", victim.is_up, 300, 1)
        until(f"{name} is ready again", lambda: name in lab.ready_nodes() and pods_run(lab), 300, 2)
        time.sleep(20)
    double = sum(len(s["found"][ADDRESS]) > 1 for s in watch.lines())
    looks = len(watch.lines())
    watch.stop()

    def short(x):
        return {"median": round(statistics.median(x), 1), "least": round(min(x), 1), "most": round(max(x), 1)}
    return {"cuts": CUTS, "answers_after_s": short(took), "app_opens_after_s": short(opened), "two_machines_answered": f"{double} of {looks} looks"}


def test(lab):
    found = {"network": network, "home": home}[KIND](lab)
    say(f"RESULT {json.dumps({'kind': KIND, 'name': NAME, **found})}")


main(test, count=2 if KIND == "network" else 3, memory=4096 if KIND == "network" else 2560)
