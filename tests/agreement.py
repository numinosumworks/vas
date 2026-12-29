"""What Vas agreed with the other works: names in the cluster, ports, backups, and a way for Nekyia to every pod.

Use: sudo python3 tests/agreement.py VAS NEKYIA. It runs only on a machine of GitHub, see .github/workflows/agreement.yml.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import given, set_range, start, state, token_of, web  # noqa: E402
from lab import Failed, main, say, until  # noqa: E402

PROGRAM, NEKYIA = sys.argv[1:3]
FIRST, LAST = "192.168.77.240", "192.168.77.245"
GATEWAY = "gateway.networking.k8s.io/v1"


def said(m, command):
    """What a command of a work answers to the owner."""
    text = m.run(f"{command} --json", check=False, timeout=400)
    try:
        return json.loads(text)
    except ValueError:
        raise Failed(f"{m.name}: {command} said: {text[:2000]}") from None


def confirmed(m, command):
    seen = said(m, command)
    done = said(m, f"{command} --confirm {seen['confirm']}") if seen.get("confirm") else seen
    if not done.get("changed"):
        raise Failed(f"{command}: {seen}, {done}")
    return seen


def managers(thing):
    return {(f["manager"], f.get("subresource", "")) for f in thing["metadata"]["managedFields"]}


def signed(lab, a):
    if not set_range(a, FIRST, LAST)["ok"]:
        raise Failed("the range is refused")
    a.kubectl("apply -f -", input=web(lab.busybox(), ["web"]))
    until("the service has an address", lambda: given(a, ["web"]), 90)
    if ("vas", "status") not in managers(a.get("service web --show-managed-fields")):
        raise Failed("the status of a service does not carry the name of Vas")
    for kind in ("leases", "configmaps"):
        for x in a.get(f"{kind} -n vas-system --show-managed-fields")["items"]:
            # Kubernetes itself puts its certificate in each namespace.
            if x["metadata"]["name"] != "kube-root-ca.crt" and managers(x) != {("vas", "")}:
                raise Failed(f"{kind} {x['metadata']['name']} was written by {managers(x)}")
    say("PASS everything that Vas writes in the cluster carries its name, with fieldManager=vas")


def connects(a):
    before = json.loads(a.run("cat /var/lib/vas/cluster.json"))
    a.run("rm /var/lib/vas/cluster.json")
    if not confirmed(a, "vas connect").get("changed") or json.loads(a.run("cat /var/lib/vas/cluster.json"))["token"] != before["token"]:
        raise Failed("connect did not find k3s by itself")
    until("Vas reaches the cluster again", lambda: said(a, "vas doctor")["healthy"], 60, 2)
    say("PASS connect finds k3s by itself")


def port(m):
    """Another program has the port of the tunnel when Vas starts."""
    m.run("systemctl stop vas; ip link del vas-wg")
    m.run("systemd-run --unit=other python3 -c 'import socket, time; s = socket.socket(2, 2); s.bind((\"\", 51830)); time.sleep(9999)'")
    m.run("systemctl start vas")
    until("Vas names the program", lambda: any(f["code"] == "PORT_IN_USE" and "python3" in f["cause"] for f in said(m, "vas status").get("faults", [])), 60)
    m.run("systemctl stop other")
    until("the tunnel is back by itself", lambda: said(m, "vas doctor").get("healthy"), 120, 2)
    say("PASS a program on UDP port 51830 is named, and the tunnel comes back by itself when the port is free")


def socket(m):
    """Vas cannot make its socket. Pods keep their network, and it comes back by itself."""
    m.run("systemctl stop vas; rm -f /run/vas/vas.sock; mkdir /run/vas/vas.sock; systemctl start vas")
    until("the log has the code", lambda: "CANNOT_LISTEN" in m.run("journalctl --no-pager -u vas -n 50"), 60)
    if said(m, "vas status").get("code") != "SERVER_NOT_RUNNING":
        raise Failed(f"without a socket: {said(m, 'vas status')}")
    m.run("rmdir /run/vas/vas.sock")
    until("Vas answers again", lambda: said(m, "vas doctor").get("healthy"), 60, 2)
    say("PASS a socket that cannot be made has the code CANNOT_LISTEN in the log, and Vas tries again by itself")


def backup(lab, a):
    secrets = [a.run("cat /var/lib/vas/key").strip(), token_of(a.get("secret vas -n vas-system")["data"])]
    place = said(a, "mkdir -p /root/safe && vas backup /root/safe")["effects"]["target"]
    text = a.run(f"cat {place}/*")
    if any(s in text for s in secrets) or a.run(f"stat -c %a {place}").strip() != "700":
        raise Failed("the backup holds a secret, or others can read it")
    if not set_range(a, "192.168.77.242", "192.168.77.243")["ok"] or not confirmed(a, "vas limit 77").get("changed"):
        raise Failed("the range or the limit cannot be changed")
    until("every machine knows the new range", lambda: all(state(m, "homes").get("last") == "192.168.77.243" for m in lab.machines), 30)
    seen = confirmed(a, f"vas restore {place}")
    until("every machine has the range of the backup", lambda: all(state(m, "homes").get("last") == LAST for m in lab.machines), 30)
    if any(json.loads(m.run("cat /var/lib/vas/shared.json"))["limit"] != 10 for m in lab.machines):
        raise Failed("the limit of the backup is not back")
    say(f"PASS a backup holds no secret, and restore puts its decisions back on every machine: {seen['effects']['lines']}")


def nekyia(lab, a, b):
    """The real Nekyia on the machine with the control server, and an app on the other machine."""
    a.put(NEKYIA, "/root/nekyia")
    until("the cluster has the Gateway API", lambda: "tlsroutes.gateway" in a.kubectl("get crd -o name", check=False), 240, 3)
    if not said(a, "/root/nekyia install").get("ok"):
        raise Failed("Nekyia cannot be installed")
    confirmed(a, "nekyia allow '*.home.example'")
    confirmed(a, "nekyia connect")
    until("k3s is back", lambda: len(lab.ready_nodes()) == len(lab.machines), 180, 2)
    script = "mkdir /www; hostname > /www/index.html; head -c 3000000 /dev/zero | tr '\\0' x > /www/large; exec httpd -f -h /www -p 8080"
    pod = {"nodeName": b.name, "terminationGracePeriodSeconds": 0, "tolerations": [{"operator": "Exists"}], "containers": [{"name": "c", "image": lab.busybox(), "imagePullPolicy": "Never", "command": ["sh", "-c", script]}]}
    a.kubectl("apply -f -", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": [
        {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "far"}, "spec": {"selector": {"matchLabels": {"app": "far"}}, "template": {"metadata": {"labels": {"app": "far"}}, "spec": pod}}},
        {"apiVersion": "v1", "kind": "Service", "metadata": {"name": "far"}, "spec": {"selector": {"app": "far"}, "ports": [{"port": 80, "targetPort": 8080}]}},
        {"apiVersion": GATEWAY, "kind": "Gateway", "metadata": {"name": "home"}, "spec": {"gatewayClassName": "nekyia", "listeners": [{"name": "http", "port": 80, "protocol": "HTTP"}]}},
        {"apiVersion": GATEWAY, "kind": "HTTPRoute", "metadata": {"name": "far"}, "spec": {"parentRefs": [{"name": "home"}], "hostnames": ["far.home.example"], "rules": [{"backendRefs": [{"name": "far", "port": 80}]}]}}]}))
    a.kubectl("rollout status deployment/far --timeout=120s", timeout=150)

    def pod_now():
        return next(p for p in a.get("pods -l app=far")["items"] if not p["metadata"].get("deletionTimestamp"))

    def phone(path="/"):
        return lab.phone(f"curl --silent --max-time 10 --header 'Host: far.home.example' http://{a.address}{path}", check=False)
    until("the phone opens the app through Nekyia", lambda: phone().strip() == pod_now()["metadata"]["name"], 60)
    where = pod_now()
    if where["spec"]["nodeName"] != b.name or len(phone("/large")) != 3_000_000:
        raise Failed("the app is not on the other machine, or a large answer does not arrive")
    a.kubectl(f"delete pod {where['metadata']['name']}")
    until("Nekyia follows the pod to its new address", lambda: phone().strip() not in ("", where["metadata"]["name"]) and phone().strip() == pod_now()["metadata"]["name"], 60)
    if said(a, "vas doctor")["healthy"] is not True:
        raise Failed(f"Vas found faults next to Nekyia: {said(a, 'vas doctor')}")
    say(f"PASS the real Nekyia on {a.name} serves an app whose only pod is on {b.name}, also a large answer, and follows it to a new address")


def test(lab):
    a, b = lab.machines
    # Nekyia turns Traefik off itself.
    start(lab, PROGRAM, without="servicelb, metrics-server, local-storage")
    signed(lab, a)
    connects(a)
    port(b)
    socket(b)
    backup(lab, a)
    nekyia(lab, a, b)


main(test, count=2, memory=3072)
