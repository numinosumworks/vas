"""Pods on three machines reach each other, and a machine with a new key waits for the owner.

It runs only on a machine of GitHub, see .github/workflows/machines.yml.
"""
import base64
import json
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
SECRET = "the-pods-say-this-in-secret"
RBAC = "rbac.authorization.k8s.io"
UNIT = """[Unit]
After=network-online.target
[Service]
ExecStart=/usr/local/bin/vas serve
Restart=always
RestartSec=1
[Install]
WantedBy=multi-user.target
"""


def account():
    """The account of Vas. It can write only in its own namespace, and it cannot read a Secret."""
    who = {"name": "vas", "namespace": "vas-system"}
    subject = [{"kind": "ServiceAccount", **who}]
    return {"apiVersion": "v1", "kind": "List", "items": [
        {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "vas-system"}},
        {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": who},
        {"apiVersion": "v1", "kind": "Secret", "metadata": {**who, "annotations": {"kubernetes.io/service-account.name": "vas"}}, "type": "kubernetes.io/service-account-token"},
        {"apiVersion": f"{RBAC}/v1", "kind": "ClusterRole", "metadata": {"name": "vas"}, "rules": [{"apiGroups": [""], "resources": ["nodes"], "verbs": ["get", "list"]}]},
        {"apiVersion": f"{RBAC}/v1", "kind": "ClusterRoleBinding", "metadata": {"name": "vas"}, "roleRef": {"apiGroup": RBAC, "kind": "ClusterRole", "name": "vas"}, "subjects": subject},
        {"apiVersion": f"{RBAC}/v1", "kind": "Role", "metadata": who, "rules": [
            {"apiGroups": [""], "resources": ["configmaps"], "verbs": ["get", "list", "create", "update"]},
            {"apiGroups": ["coordination.k8s.io"], "resources": ["leases"], "verbs": ["get", "list", "create", "update"]}]},
        {"apiVersion": f"{RBAC}/v1", "kind": "RoleBinding", "metadata": who, "roleRef": {"apiGroup": RBAC, "kind": "Role", "name": "vas"}, "subjects": subject}]}


def test(lab):
    a, b, c = lab.machines
    lab.put_k3s()
    for m in lab.machines:
        m.put(PROGRAM, "/usr/local/bin/vas")
        m.run("mkdir -p /opt/cni/bin /var/lib/vas && chmod 700 /var/lib/vas && ln -s /usr/local/bin/vas /opt/cni/bin/vas")
        m.run("for p in loopback portmap; do ln -s /var/lib/rancher/k3s/data/cni/$p /opt/cni/bin/$p; done")
        m.write("/etc/systemd/system/vas.service", UNIT)
    lab.start_k3s("flannel-backend: none\ndisable: [traefik, servicelb, metrics-server, local-storage]")
    a.kubectl("apply -f -", input=json.dumps(account()))
    until("the account has a token", lambda: a.get("secret vas -n vas-system").get("data", {}).get("token"), 30)
    data = a.get("secret vas -n vas-system")["data"]
    token = base64.b64decode(data["token"]).decode()

    def config(**user):
        cluster = {"server": "https://127.0.0.1:6444", "certificate-authority-data": data["ca.crt"]}
        return json.dumps({"apiVersion": "v1", "kind": "Config", "current-context": "x", "contexts": [{"name": "x", "context": {"cluster": "x", "user": "x"}}],
                           "clusters": [{"name": "x", "cluster": cluster}], "users": [{"name": "x", "user": user}]})

    def connect(m, text, mode="0600"):
        m.write("/root/access", text, mode)
        said = m.run("vas connect --config /root/access", check=False)
        if token in said:
            raise Failed("the token is in the answer")
        return json.loads(said)
    for what, text, mode in [("runs a program", config(token=token, exec={"command": "/usr/bin/touch", "args": ["/root/ran"], "apiVersion": "client.authentication.k8s.io/v1"}), "0600"),
                             ("has a password", config(username="a", password="b"), "0600"), ("others can read", config(token=token), "0644")]:
        if connect(a, text, mode)["ok"] or a.run("ls /root/ran /var/lib/vas/cluster.json 2>/dev/null", check=False).strip():
            raise Failed(f"a file that {what} was used")
    say("PASS `connect --config` refuses a file that runs a program, has a password, or that others can read")

    def state(m):
        return json.loads(m.run("cat /run/vas/state.json", check=False) or "{}")

    def waiting(m):
        return {f["machine"] for f in state(m).get("faults", []) if f["code"] == "MACHINE_NOT_ACCEPTED"}

    def accept(m, name):
        key = json.loads(m.run(f"vas accept {name}"))["confirm"]
        m.run(f"vas accept {name} --confirm {key}")

    def look(why):
        for m in lab.machines:
            print(f"--- {why} {m.name}", m.run("cat /run/vas/state.json; echo; wg show vas-wg peers; wg show vas-wg latest-handshakes; ip route; journalctl -u vas --no-pager | tail -5", check=False))
    for m in lab.machines:
        if not connect(m, config(token=token))["ok"]:
            raise Failed("a file with only a token was refused")
        m.write("/var/lib/vas/accepted.json", json.dumps({"v": 1, "me": m.name, "cluster": "10.42.0.0/16", "machines": []}), "0600")
        plugins = [{"type": "vas"}, {"type": "portmap", "capabilities": {"portMappings": True}}]
        m.write("/etc/cni/net.d/10-vas.conflist", json.dumps({"cniVersion": "1.0.0", "name": "vas", "plugins": plugins}))
        m.run("systemctl enable --now vas")
    names = {m.name for m in lab.machines}
    try:
        until("each machine waits for the owner", lambda: all(waiting(m) == names - {m.name} for m in lab.machines), 120, 2)
    except Failed:
        look("not waiting")
        raise
    if any(m.run("wg show vas-wg peers").strip() for m in lab.machines):
        raise Failed("a machine is in the tunnel before the owner accepted it")
    say("PASS nobody is in the tunnel before the owner accepted it")
    for m in lab.machines:
        for name in names - {m.name}:
            accept(m, name)
    until("the nodes are ready", lambda: len(lab.ready_nodes()) == 3, 120, 2)

    image = lab.busybox()

    def pod(name, m):
        command = f"mkdir /www; echo {SECRET}-$HOSTNAME > /www/index.html; httpd -f -h /www -p 8080"
        return {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name}, "spec": {"nodeName": m.name, "terminationGracePeriodSeconds": 0,
                "containers": [{"name": "c", "image": image, "imagePullPolicy": "Never", "command": ["sh", "-c", command]}]}}

    def start(pods):
        a.kubectl("apply -f -", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": pods}))
        a.kubectl("wait --for=condition=Ready pod --all --timeout=120s", timeout=150)
        return {p["metadata"]["name"]: p["status"]["podIP"] for p in a.get("pods")["items"]}

    def reaches(one, address):
        return SECRET in a.kubectl(f"exec {one} -- wget -qO- -T 3 http://{address}:8080/", check=False)

    def all_ways(address):
        return [(one, other) for one in address for other in address if not reaches(one, address[other])]
    address = start([pod(f"on-{m.name}", m) for m in lab.machines])
    try:
        until("pods on three machines reach each other in every direction", lambda: not all_ways(address), 180, 2)
    except Failed:
        print(all_ways(address))
        look("no way")
        raise
    capture = subprocess.Popen(["tcpdump", "-lnUi", "m2", "-s0", "-A"], stdout=open("/lab/capture", "wb"), stderr=open("/lab/capture.log", "wb"))
    until("tcpdump listens", lambda: "listening" in pathlib.Path("/lab/capture.log").read_text(), 20, 0.2)
    missing = all_ways(address)
    time.sleep(1)
    capture.terminate()
    capture.wait(10)
    seen = pathlib.Path("/lab/capture").read_text(errors="replace")
    packets = seen.count(f"{b.address}.51830")
    if missing or SECRET in seen or packets < 20:
        raise Failed(f"missing ways: {missing}, readable: {SECRET in seen}, packets of the tunnel: {packets}")
    say(f"PASS 9 ways between pods on three machines work. {packets} encrypted packets at machine 2, and none can be read")

    b.run("systemctl stop vas")
    address = start([pod("late", b)])
    if all_ways(address):
        raise Failed("a pod that started without the service is not reachable")
    say("PASS a pod starts and is reachable while the service of Vas is stopped")
    b.run("systemctl start vas")

    for what, spoil in [("a route", "ip route del 10.42.0.0/24"), ("the bridge", "ip link del vas0"), ("the firewall table", "nft delete table ip vas"), ("the tunnel", "ip link del vas-wg")]:
        before = time.monotonic()
        b.run(spoil)
        until(f"{what} is there again", lambda: not all_ways(address), 90, 2)
        say(f"PASS {what} was removed, and every way works again after {time.monotonic() - before:.0f} s")

    c.run("systemctl stop vas; rm /var/lib/vas/key /var/lib/vas/tunnel; ip link del vas-wg; systemctl start vas")
    until("the other machines see a new key", lambda: waiting(a) == {"m3"} and waiting(b) == {"m3"}, 90, 2)
    time.sleep(15)
    if reaches("on-m1", address["on-m3"]) or reaches("on-m3", address["on-m2"]):
        raise Failed("a machine with a new key gets traffic")
    if not reaches("on-m1", address["on-m2"]):
        raise Failed("the other machines do not reach each other any more")
    say("PASS a machine with a new key gets no traffic, and the others keep working")
    accept(a, "m3")
    accept(b, "m3")
    until("every way works after the owner accepted the key", lambda: not all_ways(address), 90, 2)
    say("PASS every way works after the owner accepted the new key")

    for m in lab.machines:
        private = m.run("cat /var/lib/vas/key").strip()
        shown = m.run("journalctl --no-pager; cat /run/vas/state.json; ps axww", timeout=60)
        if token in shown or private in shown or m.run("find /var/lib/vas /run/vas -type f -name '*key*' -perm /077").strip():
            raise Failed("a token or a private key can be seen")
    if a.kubectl("auth can-i get secrets -A --as=system:serviceaccount:vas-system:vas", check=False).strip() != "no":
        raise Failed("the account can read Secrets")
    say("PASS no token and no private key is in a log, a state file or a list of processes")


main(test, count=3, memory=2560)
