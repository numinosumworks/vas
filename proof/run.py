"""The throwaway test. Use on a machine of GitHub: sudo python3 proof/run.py target/proof"""
import json
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from lab import Failed, main, say, sh, until  # noqa: E402

PROGRAM = sys.argv[1]
SECRET = "the-pods-say-this-in-secret"


def fetch(server, pod, address, port=8080):
    """What a pod gets from an address, or nothing."""
    return server.kubectl(f"exec {pod} -- wget -qO- -T 3 http://{address}:{port}/", check=False).strip()


def test(lab):
    a, b = lab.machines
    lab.put_k3s()
    for m in lab.machines:
        m.put(PROGRAM, "/opt/cni/bin/proof")
        m.run("ln -s /var/lib/rancher/k3s/data/cni/loopback /opt/cni/bin/loopback; ln -s /var/lib/rancher/k3s/data/cni/portmap /opt/cni/bin/portmap")
    lab.start_k3s("flannel-backend: none\ndisable: [traefik, servicelb, metrics-server, local-storage]")
    print(a.run("ls -l /var/lib/rancher/k3s/data/cni /opt/cni/bin; cat /var/lib/rancher/k3s/agent/etc/containerd/config.toml; ls -l /etc/cni/net.d", check=False))
    ranges = {n["metadata"]["name"]: n["spec"]["podCIDR"].removesuffix(".0/24") for n in lab.nodes()}
    keys = {m.name: m.run(f"/opt/cni/bin/proof up {ranges[m.name]}").strip() for m in lab.machines}
    a.run(f"/opt/cni/bin/proof peer {keys['m2']} {b.address} {ranges['m2']}")
    b.run(f"/opt/cni/bin/proof peer {keys['m1']} {a.address} {ranges['m1']}")
    for m in lab.machines:
        plugins = [{"type": "proof", "range": ranges[m.name]}, {"type": "portmap", "capabilities": {"portMappings": True}}]
        m.write("/etc/cni/net.d/10-proof.conflist", json.dumps({"cniVersion": "1.0.0", "name": "proof", "plugins": plugins}))
    until("both nodes are ready", lambda: len(lab.ready_nodes()) == 2, 120, 2)
    say("PASS both nodes are ready with addresses from the program")

    image = lab.busybox()
    pods = []
    for m in lab.machines:
        for role in ("web", "friend", "stranger"):
            command = f"mkdir /www; echo {SECRET}-$HOSTNAME > /www/index.html; httpd -f -h /www -p 8080"
            spec = {"nodeName": m.name, "terminationGracePeriodSeconds": 0, "containers": [{"name": "c", "image": image, "imagePullPolicy": "Never", "command": ["sh", "-c", command]}]}
            pods.append({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": f"{role}-{m.name}", "labels": {"role": role}}, "spec": spec})
    a.kubectl("apply -f -", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": pods}))
    a.kubectl("wait --for=condition=Ready pod --all --timeout=120s", timeout=150)
    address = {p["metadata"]["name"]: p["status"]["podIP"] for p in a.get("pods")["items"]}
    print(address)
    if len(set(address.values())) != 6:
        raise Failed("two pods have one address")
    # A pod is ready a moment before its web server listens. Each one must answer itself first.
    for one in address:
        until(f"{one} answers itself", lambda: SECRET in fetch(a, one, "127.0.0.1"), 30)
    # `m2` is the cable between machine 2 and the home network.
    capture = subprocess.Popen(["tcpdump", "-lnUi", "m2", "-s0", "-A"], stdout=open("/lab/capture", "wb"), stderr=open("/lab/capture.log", "wb"))
    until("tcpdump listens", lambda: "listening" in pathlib.Path("/lab/capture.log").read_text(), 20, 0.2)
    for one in address:
        for other in address:
            if SECRET not in fetch(a, one, address[other]):
                raise Failed(f"{one} does not reach {other}")
    time.sleep(1)
    capture.terminate()
    capture.wait(10)
    print(pathlib.Path("/lab/capture.log").read_text())
    seen = pathlib.Path("/lab/capture").read_text(errors="replace")
    tunnel = seen.count(f"{b.address}.51820")
    if SECRET in seen or tunnel < 20:
        raise Failed(f"the home network shows the text: {SECRET in seen}, packets of the tunnel: {tunnel}")
    say(f"PASS 36 ways between 6 pods on two machines work. {tunnel} encrypted packets on the home network, and none can be read")

    policy = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "friends"}, "spec": {"podSelector": {"matchLabels": {"role": "web"}}, "ingress": [{"from": [{"podSelector": {"matchLabels": {"role": "friend"}}}]}]}}
    a.kubectl("apply -f -", input=json.dumps(policy))
    time.sleep(15)
    found = {(one, web): SECRET in fetch(a, one, address[web]) for one in address if not one.startswith("web") for web in ("web-m1", "web-m2")}
    works = all(got == one.startswith("friend") for (one, _), got in found.items())
    say(f"NetworkPolicy with the part of k3s works together: {works}. {found}")
    print(b.run("nft list tables; nft list chains | grep -i kube-router | head", check=False))
    a.kubectl("delete networkpolicy friends")

    def answers():
        return lab.phone(f"curl -s --connect-timeout 1 -m 1 telnet://{b.address}:22 </dev/null | head -c 3", check=False) == "SSH"
    until("SSH of m2 answers", answers, 10)
    for how in ("stopped by force", "stopped by force, and the machine loses power"):
        running = b.spawn("/opt/cni/bin/proof cut")
        until("the machine is cut off", lambda: not answers(), 20, 0.1)
        start = time.monotonic()
        b.run("pkill -KILL -x proof")
        running.wait(10)
        if "power" in how:
            b.kill()
            b.start()
        until("the machine answers again", answers, 180, 0.5)
        took = time.monotonic() - start
        say(f"PASS cut off, {how}: SSH answers again after {took:.0f} s")
        if "power" not in how and SECRET not in fetch(a, "friend-m1", address["web-m2"]):
            raise Failed("pods do not reach each other after the change was taken back")


main(test, count=2, memory=3072)
