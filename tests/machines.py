"""Pods on three machines reach each other, and a machine with a new key waits for the owner.

It runs only on a machine of GitHub, see .github/workflows/machines.yml.
"""
import json
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import accept, config, install, range_of, state, token_of, turn_on, waiting  # noqa: E402
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
SECRET = "the-pods-say-this-in-secret"

def test(lab):
    a, b, c = lab.machines
    data = install(lab, PROGRAM)
    token = token_of(data)

    def connect(m, text, mode="0600"):
        m.write("/root/access", text, mode)
        said = m.run("vas connect --config /root/access", check=False)
        if json.loads(said).get("confirm"):
            said += m.run(f"vas connect --config /root/access --confirm {json.loads(said)['confirm']}", check=False)
        if token in said:
            raise Failed("the token is in the answer")
        return json.loads(said.strip().splitlines()[-1])
    for what, text, mode in [("runs a program", config(data, token=token, exec={"command": "/usr/bin/touch", "args": ["/root/ran"], "apiVersion": "client.authentication.k8s.io/v1"}), "0600"),
                             ("has a password", config(data, username="a", password="b"), "0600"), ("others can read", config(data, token=token), "0644")]:
        if connect(a, text, mode)["ok"] or a.run("ls /root/ran /var/lib/vas/cluster.json 2>/dev/null", check=False).strip():
            raise Failed(f"a file that {what} was used")
    say("PASS `connect --config` refuses a file that runs a program, has a password, or that others can read")

    def look(why):
        for m in lab.machines:
            print(f"--- {why} {m.name}", m.run("cat /run/vas/state.json; echo; wg show vas-wg peers; wg show vas-wg latest-handshakes; ip route; journalctl -u vas --no-pager | tail -5", check=False))
    for m in lab.machines:
        if not connect(m, config(data, token=token))["ok"]:
            raise Failed("a file with only a token was refused")
        turn_on(m)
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

    for what, spoil in [("the route to another machine", f"ip route del {range_of(a)}"), ("the route to the own pods", f"ip route del {range_of(b)}"), ("the bridge", "ip link del vas0"), ("the firewall table", "nft delete table ip vas"), ("the tunnel", "ip link del vas-wg")]:
        before = time.monotonic()
        b.run(spoil)
        if what == "the tunnel":
            # The routes are gone for the fourth time in an hour, which Vas repairs only three times.
            until("Vas stops repairing", lambda: "REPAIR_STOPPED" in json.dumps(state(b).get("faults")), 60, 1)
            seen = json.loads(b.run("vas doctor --repair --json"))
            if not json.loads(b.run(f"vas doctor --repair --confirm {seen['confirm']} --json"))["changed"]:
                raise Failed("doctor --repair does not repair")
            say("PASS Vas stops after three repairs of the same part in an hour, and doctor --repair lets it go on")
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
