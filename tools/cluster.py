"""A cluster with Vas on every machine, for the tests that need one."""
import base64
import bisect
import json
import pathlib
import subprocess
import threading
import time

from lab import PHONE, Failed, until

RBAC = "rbac.authorization.k8s.io"


def account():
    """The account of Vas. It can write only in its own namespace and in the status of services, and it cannot read a Secret."""
    who = {"name": "vas", "namespace": "vas-system"}
    subject = [{"kind": "ServiceAccount", **who}]
    return {"apiVersion": "v1", "kind": "List", "items": [
        {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "vas-system"}},
        {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": who},
        {"apiVersion": "v1", "kind": "Secret", "metadata": {**who, "annotations": {"kubernetes.io/service-account.name": "vas"}}, "type": "kubernetes.io/service-account-token"},
        {"apiVersion": f"{RBAC}/v1", "kind": "ClusterRole", "metadata": {"name": "vas"}, "rules": [
            {"apiGroups": [""], "resources": ["nodes", "pods", "services"], "verbs": ["get", "list"]},
            {"apiGroups": [""], "resources": ["services/status"], "verbs": ["patch"]},
            {"apiGroups": ["discovery.k8s.io"], "resources": ["endpointslices"], "verbs": ["get", "list"]},
            {"apiGroups": ["networking.k8s.io"], "resources": ["networkpolicies"], "verbs": ["get", "list"]}]},
        {"apiVersion": f"{RBAC}/v1", "kind": "ClusterRoleBinding", "metadata": {"name": "vas"}, "roleRef": {"apiGroup": RBAC, "kind": "ClusterRole", "name": "vas"}, "subjects": subject},
        {"apiVersion": f"{RBAC}/v1", "kind": "Role", "metadata": who, "rules": [
            {"apiGroups": [""], "resources": ["configmaps"], "verbs": ["get", "list", "create", "update"]},
            {"apiGroups": ["coordination.k8s.io"], "resources": ["leases"], "verbs": ["get", "list", "create", "update"]}]},
        {"apiVersion": f"{RBAC}/v1", "kind": "RoleBinding", "metadata": who, "roleRef": {"apiGroup": RBAC, "kind": "Role", "name": "vas"}, "subjects": subject}]}


def install(lab, program, without="traefik, servicelb, metrics-server, local-storage"):
    """k3s without a network of its own, and the program of Vas, which does not run yet."""
    lab.put_k3s()
    for m in lab.machines:
        m.put(program, "/usr/local/bin/vas")
        m.run("mkdir -p /opt/cni/bin /var/lib/vas && chmod 700 /var/lib/vas && ln -s /usr/local/bin/vas /opt/cni/bin/vas")
        m.run("for p in loopback portmap; do ln -s /var/lib/rancher/k3s/data/cni/$p /opt/cni/bin/$p; done")
        m.run("groupadd --system vas")
        m.run("vas unit > /etc/systemd/system/vas.service")
    lab.start_k3s(f"flannel-backend: none\ndisable: [{without}]")
    server = lab.machines[0]
    server.kubectl("apply -f -", input=json.dumps(account()))
    until("the account has a token", lambda: server.get("secret vas -n vas-system").get("data", {}).get("token"), 30)
    return server.get("secret vas -n vas-system")["data"]


def config(data, **user):
    """A file with access to the cluster, in the form of `kubectl`."""
    cluster = {"server": "https://127.0.0.1:6444", "certificate-authority-data": data["ca.crt"]}
    return json.dumps({"apiVersion": "v1", "kind": "Config", "current-context": "x", "contexts": [{"name": "x", "context": {"cluster": "x", "user": "x"}}],
                       "clusters": [{"name": "x", "cluster": cluster}], "users": [{"name": "x", "user": user}]})


def token_of(data):
    return base64.b64decode(data["token"]).decode()


def turn_on(m):
    m.write("/var/lib/vas/accepted.json", json.dumps({"v": 1, "me": m.name, "cluster": "10.42.0.0/16", "machines": []}), "0600")
    plugins = [{"type": "vas"}, {"type": "portmap", "capabilities": {"portMappings": True}}]
    m.write("/etc/cni/net.d/10-vas.conflist", json.dumps({"cniVersion": "1.0.0", "name": "vas", "plugins": plugins}))
    m.run("systemctl enable --now vas")


def state(m, name="state"):
    return json.loads(m.run(f"cat /run/vas/{name}.json", check=False) or "{}")


def range_of(m):
    """The addresses for pods on this machine. The cluster chooses them, and not in the order of the names."""
    return json.loads(m.run("cat /var/lib/vas/wanted.json"))["range"]


def waiting(m):
    return {f["machine"] for f in state(m).get("faults", []) if f["code"] == "MACHINE_NOT_ACCEPTED"}


def accept(m, name):
    seen = json.loads(m.run(f"vas accept {name} --json"))
    m.run(f"vas accept {name} --confirm {seen['confirm']}")
    return seen


def start(lab, program, **options):
    """Everything until pods on all machines reach each other."""
    data = install(lab, program, **options)
    for m in lab.machines:
        m.write("/root/access", config(data, token=token_of(data)), "0600")
        seen = json.loads(m.run("vas connect --config /root/access"))
        m.run(f"vas connect --config /root/access --confirm {seen['confirm']} && rm /root/access")
        turn_on(m)
    names = {m.name for m in lab.machines}
    until("each machine waits for the owner", lambda: all(waiting(m) == names - {m.name} for m in lab.machines), 120, 2)
    for m in lab.machines:
        for name in names - {m.name}:
            accept(m, name)
    until("the nodes are ready", lambda: len(lab.ready_nodes()) == len(names), 180, 2)
    # The machines change their network one after the other.
    until("every machine finished its network", lambda: all(state(m).get("faults") == [] for m in lab.machines), 300, 2)


def web(image, names, **spec):
    """An app that answers with the name of its machine on every machine, and services with a home address for it."""
    command = "mkdir /www; echo app-on-$NODE > /www/index.html; exec httpd -f -h /www -p 8080"
    pod = {"tolerations": [{"operator": "Exists"}], "terminationGracePeriodSeconds": 0, "containers": [{
        "name": "c", "image": image, "imagePullPolicy": "Never", "command": ["sh", "-c", command],
        "env": [{"name": "NODE", "valueFrom": {"fieldRef": {"fieldPath": "spec.nodeName"}}}]}]}
    items = [{"apiVersion": "apps/v1", "kind": "DaemonSet", "metadata": {"name": "web"}, "spec": {
        "selector": {"matchLabels": {"app": "web"}}, "template": {"metadata": {"labels": {"app": "web"}}, "spec": pod}}}]
    items += [{"apiVersion": "v1", "kind": "Service", "metadata": {"name": n}, "spec": {"type": "LoadBalancer", "selector": {"app": "web"}, "ports": [{"port": 80, "targetPort": 8080}], **spec}} for n in names]
    return json.dumps({"apiVersion": "v1", "kind": "List", "items": items})


class Watch:
    """Looks all the time who answers for home addresses: from the phone, and on every machine itself."""

    def __init__(self, lab, addresses):
        self.lab, self.addresses, self.file = lab, addresses, lab.work / f"watch-{time.time_ns()}"
        self.doubles, self.stopping, self.rounds, self.seen, self.read = [], threading.Event(), 0, [], 0
        script = pathlib.Path(__file__).parent / "watch.py"
        self.asks = subprocess.Popen(["ip", "netns", "exec", "phone", "python3", str(script), "eth0", PHONE, str(self.file), *addresses])
        self.thread = threading.Thread(target=self.look, daemon=True)
        self.thread.start()

    def look(self):
        # A machine that is cut off from the phone can still have an address.
        while not self.stopping.wait(0.5):
            try:
                said = self.lab.each(self.on)
            except Exception as e:  # noqa: BLE001
                print("watch:", e)
                continue
            self.rounds += 1
            for a in self.addresses:
                here = [m.name for m, text in zip(self.lab.machines, said) if f"inet {a}/32" in text]
                if len(here) > 1:
                    self.doubles.append((time.time(), a, here))

    @staticmethod
    def on(m):
        try:
            return m.run("ip -4 addr show dev vas0", check=False, timeout=5)
        except Exception:  # noqa: BLE001
            return ""  # it has no power

    def lines(self, since=0.0):
        if self.file.exists():
            with open(self.file, "rb") as f:
                f.seek(self.read)
                new = f.read()
            new = new[:new.rfind(b"\n") + 1]  # the last line can be incomplete
            self.read += len(new)
            self.seen += [json.loads(line) for line in new.splitlines()]
        return self.seen[bisect.bisect_left(self.seen, since, key=lambda s: s["time"]):]

    def holder(self, address, since=None):
        """The machine that answered the phone last, and when."""
        names = {m.mac: m.name for m in self.lab.machines}
        last = ("", 0.0)
        for seen in self.lines(since or time.time() - 2):
            for mac in seen["found"][address]:
                last = (names.get(mac, mac), seen["time"])
        return last

    def silent(self, address, since):
        """The longest time in which nobody answered, in seconds."""
        longest, last = 0.0, since
        for seen in self.lines(since):
            if seen["found"][address]:
                last = seen["time"]
            longest = max(longest, seen["time"] - last)
        return longest

    def check(self):
        """Fails when two machines ever had one address at the same time."""
        two = [(seen["time"], a, macs) for seen in self.lines() for a, macs in seen["found"].items() if len(macs) > 1]
        if two or self.doubles:
            raise Failed(f"two machines had one address. Seen by the phone: {two[:5]}, on the machines: {self.doubles[:5]}")
        if self.asks.poll() is not None or not self.thread.is_alive() or not self.rounds:
            raise Failed("the watch does not run any more")
        return self.rounds

    def stop(self):
        self.stopping.set()
        self.thread.join(30)
        self.asks.terminate()


def set_range(m, first, last):
    seen = json.loads(m.run(f"vas range {first} {last} --json", check=False, timeout=120))
    if not seen["ok"]:
        return seen
    return json.loads(m.run(f"vas range {first} {last} --confirm {seen['confirm']} --json", check=False, timeout=120))


def given(server, names):
    """The home address of each service."""
    found = {}
    for s in server.get("services")["items"]:
        ingress = s["status"].get("loadBalancer", {}).get("ingress") or [{}]
        if s["metadata"]["name"] in names and ingress[0].get("ip"):
            found[s["metadata"]["name"]] = ingress[0]["ip"]
    return found


def opens(lab, address):
    """Whether the app answers the phone at its home address."""
    return "app-on-" in lab.phone(f"curl -s -m 2 http://{address}/", check=False)
