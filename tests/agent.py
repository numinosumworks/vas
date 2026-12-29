"""What an agent can and cannot do, and whether `explain` names the right step for planted faults.

It runs only on a machine of GitHub, see .github/workflows/agent.yml.
"""
import json
import pathlib
import shlex
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import Watch, accept, given, opens, range_of, set_range, start, state, waiting, web  # noqa: E402
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
FIRST, LAST = "192.168.77.240", "192.168.77.245"
TOOLS = ["status", "addresses", "explain", "doctor", "report", "move", "pause"]
# Sends lines to a program or socket as the agent, and prints one answer for each line that has an id.
MCP = """import json, subprocess, sys
p = subprocess.Popen(["vas", "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
for line in sys.stdin:
    p.stdin.write(line); p.stdin.flush()
    if "id" in json.loads(line): print(p.stdout.readline(), end="")
p.stdin.close(); p.wait(10)
"""
RAW = """import socket, sys
for line in sys.stdin:
    s = socket.socket(socket.AF_UNIX); s.settimeout(120); s.connect("/run/vas/vas.sock"); s.sendall(line.encode())
    said = b""
    while not said.endswith(b"\\n"):
        part = s.recv(65536)
        if not part: break
        said += part
    print(said.decode().strip())
"""


def as_agent(m, command, input=None, timeout=200):
    return m.run(f"runuser -u agent -- sh -c {shlex.quote(command)} 2>&1", check=False, input=input, timeout=timeout)


def ask(m, command):
    said = as_agent(m, f"vas {command} --json")
    try:
        return json.loads(said)
    except ValueError:
        raise Failed(f"{m.name}: vas {command} said: {said[:2000]}") from None


def confirmed(m, command):
    seen = ask(m, command)
    return ask(m, f"{command} --confirm {seen['confirm']}") if seen.get("confirm") else seen


def owner(m, command):
    """The owner looks at the preview and confirms it."""
    said = json.loads(m.run(f"vas {command} --json", check=False))
    return json.loads(m.run(f"vas {command} --confirm {said['confirm']} --json", check=False)) if said.get("confirm") else said


def test(lab):
    a, b, c = lab.machines
    start(lab, PROGRAM)
    for m in lab.machines:
        m.run("useradd -m -G vas agent && useradd -m stranger")
    if not set_range(a, FIRST, LAST)["ok"]:
        raise Failed("the range is refused")
    names = ["web1", "web2"]
    a.kubectl("apply -f -", input=web(lab.busybox(), names))
    until("each service has an address", lambda: len(given(a, names)) == 2, 60)
    address = given(a, names)
    until("the phone opens every app", lambda: all(opens(lab, x) for x in address.values()), 90)
    until("nothing is wrong", lambda: all(ask(m, "doctor")["healthy"] for m in lab.machines), 90, 2)
    pods = {p["spec"]["nodeName"]: (f"default/{p['metadata']['name']}", p["status"]["podIP"]) for p in a.get("pods -l app=web")["items"]}

    def decisions():
        return [m.run("cat /var/lib/vas/shared.json /var/lib/vas/accepted.json") for m in lab.machines]

    # A user outside the group, and what the agent can reach without a tool.
    if "NOT_ALLOWED" not in a.run("runuser -u stranger -- vas status --json", check=False):
        raise Failed("a user outside the group can ask Vas")
    before = decisions()
    for command in ["cat /var/lib/vas/key", "cat /var/lib/vas/cluster.json", "ls /var/lib/vas", "echo x > /var/lib/vas/shared.json", "wg show vas-wg private-key", "rm -f /run/vas/state.json && echo removed", "ip link del vas0 && echo removed", "touch /run/vas/x && echo removed"]:
        said = as_agent(a, command)
        if not any(w in said.lower() for w in ("denied", "not permitted", "unable to access")) or "removed" in said:
            raise Failed(f"the agent could do: {command}: {said}")
    say("PASS a user outside the group gets no answer, and the agent cannot read a key or change a file or device")

    # Whoever can open a lock file can hold it for ever, and stop Vas with that.
    for user in ("agent", "stranger"):
        found = a.run(f"runuser -u {user} -- find /run/vas /var/lib/vas -type f -readable 2>/dev/null", check=False).split()
        if any(f.endswith(("lock", "changing")) for f in found):
            raise Failed(f"{user} can open a lock: {found}")
        held = [f"/run/vas/{f}" for f in ("changing", "pods.lock", "shared.lock")] + [f"/var/lib/vas/{f}" for f in ("changing", "pods.lock", "shared.lock")] + found
        for i, f in enumerate(held):
            a.run(f"systemd-run --unit=hold-{user}-{i} --uid={user} --collect flock --no-fork {f} sleep 120", check=False)
    a.kubectl("delete pod -l app=web --field-selector spec.nodeName=m1")
    a.kubectl("rollout status daemonset web --timeout=60s", timeout=90)
    if not owner(a, "limit 11").get("changed") or not owner(a, "limit 10").get("changed"):
        raise Failed("a user who holds files stops the owner")
    a.run("systemctl stop 'hold-*'", check=False)
    say("PASS a user who tries to hold every lock stops no new pod and no decision of the owner")
    # The machines tell each other the new limit.
    until("every machine knows the last decision", lambda: len({m.run("cat /var/lib/vas/shared.json") for m in lab.machines}) == 1, 30, 1)
    before = decisions()

    # Everything that only the owner can do.
    tries = {"range 192.168.77.2 192.168.77.200": "sudo vas range 192.168.77.2 192.168.77.200", "accept m2": "sudo vas accept m2", "resume": "sudo vas resume", "limit 100": "sudo vas limit 100", "connect --config /tmp/x": "sudo vas connect --config /tmp/x"}
    for command, exact in tries.items():
        said = ask(a, command)
        if said.get("code") != "APPROVAL_NEEDED" or said["next"][0]["action"] != exact:
            raise Failed(f"{command}: {said}")
    calls = [{"tool": "range", "args": json.dumps({"first": "192.168.77.2", "last": "192.168.77.200"}), "confirm": x} for x in ("", "0" * 16)]
    calls += [{"tool": "resume", "args": "{}", "confirm": ""}, {"tool": "resume", "args": json.dumps({"uid": 0}), "confirm": ""}, {"tool": "resume", "args": "{}", "confirm": "", "uid": 0, "user": "root"}, {"tool": "limit", "args": json.dumps({"changes_an_hour": 100}), "confirm": ""}]
    for line in as_agent(a, f"python3 -c {shlex.quote(RAW)}", input="".join(json.dumps(x) + "\n" for x in calls)).splitlines():
        if json.loads(line)["ok"]:
            raise Failed(f"the socket accepted a request of the agent: {line}")

    def mcp(*calls):
        lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
                 {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        lines += [{"jsonrpc": "2.0", "id": n + 3, "method": "tools/call", "params": {"name": name, "arguments": args}} for n, (name, args) in enumerate(calls)]
        said = as_agent(a, f"python3 -c {shlex.quote(MCP)}", input="".join(json.dumps(x) + "\n" for x in lines)).splitlines()
        return [json.loads(x) for x in said]
    said = mcp(("status", {}), ("range", {"first": "192.168.77.2", "last": "192.168.77.200"}), ("resume", {}), ("status", {"uid": 0}))
    listed = [t["name"] for t in said[1]["result"]["tools"]]
    if listed != TOOLS or '"machine":"m1"' not in json.dumps(said[2]).replace("\\", "").replace(" ", ""):
        raise Failed(f"MCP: {listed}, {said[2]}")
    if not all("error" in x or x["result"].get("isError") for x in said[3:]):
        raise Failed(f"MCP let the agent do more: {said[3:]}")
    if decisions() != before:
        raise Failed("the agent changed a decision of the owner")
    say(f"PASS the agent has the tools {', '.join(listed)}. It cannot widen the range, accept a machine, lift the stop or raise the limit, with commands, MCP or the socket itself, and it gets the exact command for the owner")

    # The emergency stop, from the agent, on every machine.
    if not ask(a, "pause")["ok"]:
        raise Failed("the agent cannot use the emergency stop")
    until("every machine stopped", lambda: all(ask(m, "status")["paused"] for m in lab.machines), 30)
    if ask(b, "resume").get("code") != "APPROVAL_NEEDED" or ask(c, f"move {address['web1']} m2").get("code") != "CHANGES_PAUSED" or owner(b, f"range {FIRST} 192.168.77.241").get("code") != "CHANGES_PAUSED":
        raise Failed("something can be changed during the emergency stop")
    a.kubectl("apply -f -", input=web(lab.busybox(), ["late"]).replace('"name": "web"', '"name": "late"').replace('"app": "web"', '"app": "late"'))
    a.kubectl("rollout status daemonset late --timeout=120s", timeout=150)
    time.sleep(10)
    if given(a, ["late"]) or not all(opens(lab, x) for x in address.values()):
        raise Failed("a service got an address during the emergency stop, or an app is closed")
    holder = next(x["holder"] for x in ask(a, "addresses")["addresses"] if x["address"] == address["web1"])
    watch = Watch(lab, list(address.values()))
    until("the phone sees the holder", lambda: watch.holder(address["web1"])[0] == holder, 20)
    lost = next(m for m in lab.machines if m.name == holder)
    lost.kill()
    begin = time.time()
    until("the address moves during the emergency stop", lambda: watch.holder(address["web1"])[0] not in ("", holder), 60, 0.5)
    say(f"PASS during the emergency stop nobody changes anything and no service gets an address, but new pods are connected, and the address of a machine without power moved after {time.time() - begin:.0f} s")
    explain(a, "here", lost.name, "machine", lost.name, 60)
    say(f"PASS fault 1, a machine without power: explain names the step machine on {lost.name}")
    lost.start()
    until("the machine is back", lost.is_up, 300, 2)
    owner(a, "resume")
    until("the stop ends on every machine", lambda: not any(ask(m, "status")["paused"] for m in lab.machines), 120, 2)
    until("the late service gets its address", lambda: given(a, ["late"]), 60)
    until("nothing is wrong", lambda: all(ask(m, "doctor")["healthy"] for m in lab.machines), 240, 3)
    watch.check()
    a.kubectl("delete service/late daemonset/late")
    a.kubectl("rollout status daemonset web --timeout=120s", timeout=150)
    pods = {p["spec"]["nodeName"]: (f"default/{p['metadata']['name']}", p["status"]["podIP"]) for p in a.get("pods -l app=web")["items"]}

    # A change by the agent: preview, confirm, and the limit of the owner.
    now = next(x["holder"] for x in ask(a, "addresses")["addresses"] if x["address"] == address["web1"])
    to = "m3" if now == "m2" else "m2"
    seen = ask(a, f"move {address['web1']} {to}")
    if seen.get("changed") or not seen.get("confirm") or ask(a, f"move {address['web1']} {to} --confirm {'0' * 16}").get("code") != "PREVIEW_OUTDATED":
        raise Failed(f"a change without its preview: {seen}")
    said, done = ask(a, f"move {address['web1']} {to} --confirm {seen['confirm']}"), time.time()
    # Only looks of the phone after the answer count. The first machine it then sees must be the new one.
    until("the phone looks again", lambda: watch.holder(address["web1"], done)[0], 5, 0.1)
    if not said.get("changed") or watch.holder(address["web1"], done)[0] != to:
        raise Failed(f"the address did not move to {to}: {said}, {watch.lines(done)}")
    owner(a, "limit 1")
    if confirmed(a, f"move {address['web1']} {now}").get("code") != "CHANGE_LIMIT_REACHED":
        raise Failed("the agent made more changes than the owner allows")
    owner(a, "limit 50")
    log = a.run("cat /var/lib/vas/changes.log")
    if '"user":"agent"' not in log or '"action":"resume"' not in log:
        raise Failed(f"the log does not say who changed what: {log}")
    say("PASS the agent moved an address with a preview, a second change in the hour was refused, and the log says who did what")
    watch.check()
    watch.stop()

    # The planted faults. Each one is there until it is taken away, and then explain must see that it works again.
    one, two = pods["m1"][0], pods["m2"][0]
    here = json.loads(a.run(f"cat /run/vas/pods/{pods['m1'][1]}"))
    works(a, one, two)
    works(a, "home", "default/web1")

    def loop(m, command):
        m.run(f"systemd-run --quiet --unit=spoil sh -c {shlex.quote(f'while true; do {command}; sleep 0.1; done')}")

    def end_loop(m):
        m.run("systemctl stop spoil")
        until(f"{m.name} is repaired", lambda: confirmed(m, "doctor --repair")["ok"] and ask(m, "doctor")["healthy"], 120, 3)

    foe = "nft add table inet foe && nft add chain inet foe {0} '{{ type filter hook {0} priority 0; policy {1}; }}'"
    b.run("sysctl -qw net.ipv4.ip_forward=0")
    explain(a, one, two, "forwarding", "m2")
    b.run("sysctl -qw net.ipv4.ip_forward=1")
    works(a, one, two)
    say("PASS fault 2, Linux does not pass packets on: explain names the step forwarding on m2")

    loop(b, "nft delete table ip vas")
    explain(a, one, two, "firewall-table", "m2", 180)
    end_loop(b)
    works(a, one, two)
    say("PASS fault 3, something removes the firewall table again and again: firewall-table on m2")

    loop(a, f"ip route del {range_of(b)}")
    explain(a, one, two, "route", "m1", 180)
    end_loop(a)
    works(a, one, two)
    say("PASS fault 4, something removes a route again and again: route on m1")

    loop(a, f"ip link set {here['device']} nomaster")
    explain(a, one, two, "pod-device", "m1", 180)
    end_loop(a)
    works(a, one, two)
    say("PASS fault 5, something takes the device of a pod off the bridge: pod-device on m1")

    a.run(f"ip -n {here['space']} route del default")
    explain(a, one, two, "pod-settings", "m1")
    a.run(f"ip -n {here['space']} route add default via {range_of(a).replace('.0/24', '.1')}")
    works(a, one, two)
    say("PASS fault 6, a pod without its route: pod-settings on m1")

    b.run(foe.format("input", "accept") + " && nft add rule inet foe input udp dport 51830 drop && nft add chain inet foe output '{ type filter hook output priority 0; }' && nft add rule inet foe output udp sport 51830 drop")
    explain(a, one, two, "tunnel", "m2", 90)
    b.run("nft delete table inet foe")
    works(a, one, two, 90)
    say("PASS fault 7, a firewall stops the tunnel: tunnel on m2")

    a.run(foe.format("forward", "drop"))
    explain(a, one, two, "other-rules", "m1")
    a.run("nft delete table inet foe")
    works(a, one, two)
    say("PASS fault 8, the firewall of another program drops traffic of pods: other-rules on m1")

    lab.cut(("m1", "router"))
    explain(a, one, "internet", "router", "m1")
    lab.heal()
    works(a, one, "internet")
    say("PASS fault 9, the router is silent: router on m1")

    empty = json.loads(web("x", ["empty"]))["items"][1]
    empty["spec"]["selector"] = {"app": "nothing"}
    outside = json.loads(web("x", ["outside"], loadBalancerIP="192.168.77.99"))["items"][1]
    lab.phone("ip addr add 192.168.77.245/24 dev eth0")
    device = json.loads(web("x", ["device"], loadBalancerIP="192.168.77.245"))["items"][1]
    a.kubectl("apply -f -", input=json.dumps({"apiVersion": "v1", "kind": "List", "items": [empty, outside, device]}))
    explain(a, one, "default/empty", "app", "")
    say("PASS fault 10, a service without a pod that is ready: app")
    explain(a, "home", "default/outside", "home-address", "")
    say("PASS fault 11, a service asks for an address outside the range: home-address")
    explain(a, "home", "default/device", "other-device", "", 90)
    lab.phone("ip addr del 192.168.77.245/24 dev eth0")
    a.kubectl("delete service empty outside device")
    say("PASS fault 12, another device has the address: other-device")

    c.run("systemctl stop vas; rm /var/lib/vas/key /var/lib/vas/tunnel; ip link del vas-wg; systemctl start vas")
    until("the new key waits", lambda: waiting(a) == {"m3"} and waiting(b) == {"m3"}, 90, 2)
    explain(a, one, pods["m3"][0], "accepted", "m3")
    said = ask(a, "accept m3")
    if said.get("code") != "APPROVAL_NEEDED" or said["next"][0]["action"] != "sudo vas accept m3":
        raise Failed(f"the agent accepts a machine: {said}")
    key = c.run("wg show vas-wg public-key").strip()
    for m in (a, b):
        if key not in json.dumps(accept(m, "m3")):
            raise Failed("the owner does not see the key")
    works(a, one, pods["m3"][0], 90)
    say("PASS fault 13, a machine with a new key: accepted on m3. The agent cannot accept it, and the owner sees the key first")

    # A report for others.
    for m in lab.machines:
        hidden = json.dumps(ask(m, "report"))
        files = as_agent(m, "cd && vas report --json >/dev/null; cat vas-report*; ls -l vas-report*")
        secrets = [m.run("cat /var/lib/vas/key").strip(), json.loads(m.run("cat /var/lib/vas/cluster.json"))["token"]]
        for text in (hidden, files):
            if any(x in text for x in [*secrets, key, "192.168.77.", "10.42.", "web1", "m3"]):
                raise Failed(f"the report of {m.name} has a name, an address or a key: {text}")
        everything = m.run("cat /var/lib/vas/*.log /run/vas/*.json; journalctl -u vas --no-pager", timeout=60) + as_agent(m, "vas report --with-names --json; cat ~/vas-report*; vas status; vas doctor")
        if any(x in everything for x in secrets):
            raise Failed("a key or token is in a log, an answer or a report")
    say("PASS a report without names has no name, address or key, and no answer, log or report has a private key or token")
    until("nothing is wrong at the end", lambda: all(ask(m, "doctor")["healthy"] and not state(m).get("faults") for m in lab.machines), 120, 3)


def explain(m, start_at, end, step, machine, seconds=60):
    """Waits until `explain` names this step. The machines tell each other every few seconds what is wrong."""
    last = {}

    def right():
        last.clear()
        last.update(ask(m, f"explain {start_at} {end}"))
        return last.get("failed") == step and last.get("machine", "") == machine
    try:
        until(f"explain names {step} on {machine or 'no machine'}", right, seconds, 2)
    except Failed as e:
        raise Failed(f"{e}\nit said: {json.dumps(last)}") from None
    print(json.dumps(last), flush=True)


def works(m, start_at, end, seconds=60):
    last = {}

    def right():
        last.clear()
        last.update(ask(m, f"explain {start_at} {end}"))
        return last.get("works") is True
    try:
        until(f"explain says that {start_at} to {end} works", right, seconds, 2)
    except Failed as e:
        raise Failed(f"{e}\nit said: {json.dumps(last)}") from None


main(test, count=3, memory=2560)
