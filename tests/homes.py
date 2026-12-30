"""Apps get an address on the home network, and it moves without two machines ever having it.

It runs only on a machine of GitHub, see .github/workflows/homes.yml.
"""
import itertools
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import Watch, given, opens, range_of, set_range, start, state, web  # noqa: E402
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
FIRST, LAST = "192.168.77.240", "192.168.77.245"
NAMES = ["web1", "web2", "web3", "web4"]


def test(lab):
    a, b, c = lab.machines
    start(lab, PROGRAM)

    # Another device has an address in the range.
    lab.phone("ip addr add 192.168.77.241/24 dev eth0")
    for first, last, code in [(FIRST, LAST, "ADDRESS_IN_USE"), ("192.168.77.1", "192.168.77.9", "BAD_INPUT"), (FIRST, "192.168.77.255", "BAD_INPUT")]:
        said = set_range(a, first, last)
        if said.get("code") != code:
            raise Failed(f"the range {first} to {last}: {said}")
    say("PASS a range with the router, another device or the address for all devices is refused")
    lab.phone("ip addr del 192.168.77.241/24 dev eth0")
    if not set_range(a, FIRST, LAST)["ok"]:
        raise Failed("the range is refused")
    until("every machine knows the range", lambda: all(state(m, "homes").get("last") == LAST for m in lab.machines), 30)

    # The device comes back before a service gets its address.
    lab.phone("ip addr add 192.168.77.241/24 dev eth0")
    a.kubectl("apply -f -", input=web(lab.busybox(), NAMES))
    until("each service has an address", lambda: len(given(a, NAMES)) == 4, 60)
    address = given(a, NAMES)
    if len(set(address.values())) != 4 or "192.168.77.241" in address.values() or not set(address.values()) <= {f"192.168.77.{n}" for n in range(240, 246)}:
        raise Failed(f"wrong addresses: {address}")
    if not any(f["code"] == "ADDRESS_IN_USE" and "192.168.77.241" in f["cause"] for m in lab.machines for f in state(m, "homes")["faults"]):
        raise Failed("no machine names the device that has an address of the range")
    say(f"PASS four services have their own address, and the one of another device is left out and named: {address}")
    watch = Watch(lab, list(address.values()))
    until("the phone opens every app", lambda: all(opens(lab, x) for x in address.values()), 90)
    holders = {x: watch.holder(x)[0] for x in address.values()}
    if a.name in holders.values():
        raise Failed(f"the machine with the control server holds an address: {holders}")
    say(f"PASS the phone opens every app at its home address, held by {holders}")
    one = address["web1"]

    # Messages that do not come from another machine of the cluster.
    lie = json.dumps({"v": 1, "shared": {"v": 1, "epoch": 99, "first": "192.168.77.1", "last": "192.168.77.250", "paused": False}})
    lab.phone(f"command -v nc && echo '{lie}' > /lab/lie")
    lab.phone(f"for m in {a.address} {b.address}; do nc -u -w 1 -p 983 $m 983 < /lab/lie; done", check=False)
    lab.phone(f"ip route add 10.42.0.0/16 via {a.address}; nc -u -w 1 -p 983 {range_of(a).replace('.0/24', '.1')} 983 < /lab/lie; ip route del 10.42.0.0/16", check=False)
    pod = a.kubectl("get pods -l app=web -o name").split()[0]
    for target in [range_of(m).replace(".0/24", ".1") for m in lab.machines]:
        said = a.kubectl(f"exec -i {pod} -- sh -c 'cat > /tmp/lie; nc -u -w 1 -p 983 {target} 983 < /tmp/lie 2>&1'", check=False, input=lie)
        if "option" in said or "Usage" in said:
            raise Failed(f"the pod cannot send: {said}")
    time.sleep(3)
    if any(state(m, "homes")["last"] != LAST or json.loads(m.run("cat /var/lib/vas/shared.json"))["epoch"] == 99 for m in lab.machines):
        raise Failed("a message from a pod or from the home network widened the range")
    say("PASS a message from a pod or from the home network does not widen the range")

    # Moving on request, by the way that `move` uses.
    was = watch.holder(one)[0]
    to = next(m.name for m in (b, c) if m.name != was)
    begin = time.time()
    a.kubectl(f"annotate lease -n vas-system home-{one.replace('.', '-')} numinosumworks.github.io/next={to}")
    until("the address moved", lambda: watch.holder(one)[0] == to, 40, 0.5)
    say(f"PASS the address moved from {was} to {to} after {time.time() - begin:.1f} s, nobody answered for {watch.silent(one, begin):.1f} s")

    # Only a machine with a ready pod can hold it.
    a.kubectl("patch service web2 -p '{\"spec\":{\"externalTrafficPolicy\":\"Local\"}}'")
    a.kubectl("patch daemonset web -p '{\"spec\":{\"template\":{\"spec\":{\"nodeSelector\":{\"kubernetes.io/hostname\":\"m1\"}}}}}'")
    until("the address follows the only pod", lambda: watch.holder(address["web2"])[0] == a.name and opens(lab, address["web2"]), 120)
    say("PASS with the policy Local the address follows the pod")
    a.kubectl("patch daemonset web -p '{\"spec\":{\"template\":{\"spec\":{\"nodeSelector\":null}}}}'")
    a.kubectl("patch service web2 -p '{\"spec\":{\"externalTrafficPolicy\":\"Cluster\"}}'")
    a.kubectl("rollout status daemonset web --timeout=120s", timeout=150)
    until("the phone opens every app", lambda: all(opens(lab, x) for x in address.values()), 90)

    # Without the control server.
    begin = time.time()
    a.run("systemctl stop k3s")
    time.sleep(180)
    silent = {x: round(watch.silent(x, begin), 1) for x in address.values()}
    closed = [x for x in address.values() if not opens(lab, x) and not opens(lab, x)]
    a.run("systemctl start --no-block k3s")
    if max(silent.values()) > 2 or closed:
        raise Failed(f"without the control server: nobody answered for {silent} s, closed: {closed}")
    say(f"PASS the control server was stopped for 180 s, and every home address still answered. Longest silence: {max(silent.values())} s")
    until("the control server is back", lambda: "ok" in a.kubectl("get --raw /readyz", check=False), 180, 2)

    # The service of Vas is stopped by force.
    begin = time.time()
    for m in lab.machines:
        m.run("systemctl kill -s KILL vas")
    time.sleep(20)
    silent = {x: round(watch.silent(x, begin), 1) for x in address.values()}
    if max(silent.values()) > 2:
        raise Failed(f"after Vas was stopped by force nobody answered for {silent}")
    say("PASS Vas was stopped by force on every machine, and systemd started it again. Every address kept answering")
    watch.check()

    # Every combination of ways that are cut.
    pairs = [("m1", "m2"), ("m1", "m3"), ("m2", "m3"), ("m1", "router"), ("m2", "router"), ("m3", "router")]
    count = 0
    for size in range(1, len(pairs) + 1):
        for cuts in itertools.combinations(pairs, size):
            begin = time.time()
            lab.cut(*cuts)
            time.sleep(25)
            watch.check()
            answered = sum(watch.holder(x)[0] != "" for x in address.values())
            lab.heal()
            until(f"every address answers after {cuts}", lambda: all(watch.holder(x)[0] for x in address.values()), 60, 0.5)
            count += 1
            print(f"cut {cuts}: {answered} of 4 answered at the end, and all again {time.time() - begin - 25:.0f} s after it", flush=True)
    time.sleep(5)
    rounds = watch.check()
    say(f"PASS {count} combinations of cut ways. Two machines never had the same address, seen {rounds} times on every machine and twice a second by the phone")

    # When nothing asks for the address any more.
    a.kubectl("delete service web1")
    until("the address is gone", lambda: watch.holder(one)[0] == "", 30)
    say("PASS nobody answers for the address of a deleted service")
    watch.stop()


main(test, count=3, memory=2560)
