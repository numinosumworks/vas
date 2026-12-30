"""1,000 pods come and go on one machine, and no address is used twice or left over.

It runs only on a machine of GitHub, see .github/workflows/pods.yml. The service of Vas does not run
in this test, so every pod is connected without it.
"""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
WAVES, WAVE = 10, 100
SETTINGS = '{"cniVersion":"1.1.0","name":"vas","type":"vas"}'
# Calls Vas as Kubernetes does: what to do, the number of the pod, and how long the call may live.
CALL = f"""#!/bin/sh
export CNI_COMMAND=$1 CNI_CONTAINERID=t$2 CNI_NETNS=/var/run/netns/t$2 CNI_IFNAME=eth0 CNI_PATH=/opt/cni/bin
echo '{SETTINGS}' | timeout -s KILL ${{3:-60}} /opt/cni/bin/vas > /root/out-$1-$2 2>&1
"""


def test(lab):
    m = lab.machines[0]
    lab.put_k3s()
    m.put(PROGRAM, "/usr/local/bin/vas")
    m.run("mkdir -p /opt/cni/bin /var/lib/vas && chmod 700 /var/lib/vas && ln -s /usr/local/bin/vas /opt/cni/bin/vas")
    m.run("for p in loopback portmap; do ln -s /var/lib/rancher/k3s/data/cni/$p /opt/cni/bin/$p; done")

    def files():
        return m.run("ls /run/vas/pods").split()

    def devices():
        return [w for w in m.run("ls /sys/class/net").split() if w.startswith("vas") and w not in ("vas0", "vas-wg")]

    def addresses():
        """The addresses that are really set in the network namespaces."""
        lines = m.run("for n in $(ls /run/netns); do ip -n $n -4 -o addr show dev eth0 2>/dev/null; done", check=False, timeout=300).splitlines()
        return [line.split()[3].split("/")[0] for line in lines]

    def nothing_left(when):
        until(f"nothing is left over {when}", lambda: not files() and not devices(), 90)

    # Without Kubernetes: many calls at once, and some of them are stopped by force.
    m.write("/var/lib/vas/wanted.json", json.dumps({"v": 1, "range": "10.42.0.0/24", "cluster": "10.42.0.0/16", "others": []}), "0600")
    print(m.run("vas apply"))
    m.write("/root/call.sh", CALL, "0755")
    m.run("for i in $(seq 200); do ip netns add t$i; done")
    m.run("seq 200 | xargs -P 20 -I N /root/call.sh ADD N", check=False, timeout=300)
    real = addresses()
    if len(real) != 200 or len(set(real)) != 200 or sorted(real) != sorted(files()):
        raise Failed(f"{len(real)} addresses, {len(set(real))} different ones, {len(files())} files")
    say("PASS 200 calls, 20 at a time, gave 200 different addresses")
    m.run("seq 200 | xargs -P 20 -I N /root/call.sh DEL N", timeout=300)
    nothing_left("after 200 pods")

    # Each call gets up to 0.4 seconds to live, so it stops at another moment. Most moments are early,
    # because a fast machine finishes a call within 0.03 seconds.
    m.run("seq 200 | xargs -P 10 -I N sh -c '/root/call.sh ADD N $(printf 0.%06d $((N * N * 10)))'", check=False, timeout=300)
    stopped = 200 - int(m.run("grep -l '\"ips\"' /root/out-ADD-* | wc -l"))
    real = addresses()
    if len(set(real)) != len(real) or not 20 <= stopped <= 180:
        raise Failed(f"an address was given twice, or the calls did not stop at different moments: {stopped} of 200")
    m.run("seq 200 | xargs -P 20 -I N /root/call.sh DEL N", timeout=300)
    nothing_left("after calls that were stopped by force")
    say(f"PASS {stopped} of 200 calls were stopped by force. No address was given twice, and nothing is left over")
    m.run("for i in $(seq 200); do ip netns del t$i; done; rm -f /root/out-*")

    # With Kubernetes.
    plugins = [{"type": "vas"}, {"type": "portmap", "capabilities": {"portMappings": True}}]
    m.write("/etc/cni/net.d/10-vas.conflist", json.dumps({"cniVersion": "1.0.0", "name": "vas", "plugins": plugins}))
    lab.start_k3s("flannel-backend: none\ndisable: [traefik, servicelb, metrics-server, local-storage]\nkubelet-arg: [max-pods=200]")
    until("the node is ready", lambda: len(lab.ready_nodes()) == 1, 120, 2)
    web = {"name": "c", "image": lab.busybox(), "imagePullPolicy": "Never", "command": ["sh", "-c", "mkdir /www; hostname > /www/index.html; exec httpd -f -h /www -p 8080"]}

    def pod(name, **extra):
        return {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name}, "spec": {"terminationGracePeriodSeconds": 0, "containers": [{**web, **extra}]}}

    def pod_addresses():
        """The addresses that Kubernetes knows, without pods that use the network of the machine."""
        return {p["status"]["podIP"] for p in m.get("pods -A")["items"] if p["status"].get("podIP") and not p["spec"].get("hostNetwork") and p["status"]["phase"] == "Running"}
    # Kubernetes refuses pods until it has made this account, a moment after the node is ready.
    until("the default account exists", lambda: m.get("serviceaccount default"), 60)
    m.kubectl("apply -f -", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": [pod("one", ports=[{"containerPort": 8080, "hostPort": 8088}]), pod("two")]}))
    m.kubectl("wait --for=condition=Ready pod one two --timeout=120s", timeout=150)
    one = m.get("pod one")["status"]["podIP"]
    until("a pod reaches the other", lambda: "one" in m.kubectl(f"exec two -- wget -qO- -T 3 http://{one}:8080/"), 30)
    until("the port of the machine leads to the pod", lambda: "one" in lab.phone(f"curl -s -m 3 http://{m.address}:8088/", check=False), 30)
    say("PASS a pod reaches the other, and another device at home reaches a pod through a port of the machine")
    m.kubectl("delete pod one two --wait=true")

    many = {"metadata": {"labels": {"app": "many"}}, "spec": {"terminationGracePeriodSeconds": 0, "containers": [{**web, "command": ["sleep", "100000"]}]}}
    m.kubectl("apply -f -", input=json.dumps({"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "many"}, "spec": {"replicas": 0, "selector": {"matchLabels": {"app": "many"}}, "template": many}}))
    seen = set()
    for wave in range(WAVES):
        start = time.monotonic()
        m.kubectl(f"scale deployment many --replicas={WAVE}")
        m.kubectl("rollout status deployment many --timeout=400s", timeout=420)
        pods = [p for p in m.get("pods -l app=many")["items"] if "deletionTimestamp" not in p["metadata"]]
        said, real = [p["status"]["podIP"] for p in pods], addresses()
        if len(pods) != WAVE or len(set(said)) != WAVE or len(set(real)) != len(real) or not set(said) <= set(real):
            raise Failed(f"wave {wave + 1}: {len(pods)} pods, {len(set(said))} addresses, {len(real)} really set, {len(set(real))} different ones")
        seen |= {p["metadata"]["uid"] for p in pods}
        m.kubectl("scale deployment many --replicas=0")
        until("the pods are gone", lambda: not m.get("pods -l app=many")["items"], 300, 2)
        say(f"wave {wave + 1}: {WAVE} pods came and went in {time.monotonic() - start:.0f} s")
    until("only the pods of the system have an address", lambda: set(files()) == pod_addresses() and len(devices()) == len(files()), 90)
    if len(seen) != WAVES * WAVE:
        raise Failed(f"only {len(seen)} different pods")
    say(f"PASS {len(seen)} pods were started and removed without the service. No address was used twice, and none is left over")


main(test, count=1, memory=6144)
