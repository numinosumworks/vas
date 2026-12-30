"""A machine loses power 100 times, and its home address answers on another machine within 30 seconds.

It runs only on a machine of GitHub, see .github/workflows/power.yml.
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import Watch, given, opens, set_range, start, web  # noqa: E402
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
TIMES = 100


def test(lab):
    server = lab.machines[0]
    start(lab, PROGRAM)
    if not set_range(server, "192.168.77.240", "192.168.77.245")["ok"]:
        raise Failed("the range is refused")
    server.kubectl("apply -f -", input=web(lab.busybox(), ["web1"]))
    until("the service has an address", lambda: given(server, ["web1"]), 60)
    address = given(server, ["web1"])["web1"]
    watch = Watch(lab, [address])
    until("the phone opens the app", lambda: opens(lab, address), 90)
    until("the watcher saw who holds it", lambda: watch.holder(address)[0], 30)
    took, opened = [], []
    for n in range(1, TIMES + 1):
        name = watch.holder(address)[0]
        victim = next(m for m in lab.machines if m.name == name)
        if victim is server:
            raise Failed("the machine with the control server holds the address, although others can")
        begin = time.time()
        victim.kill()
        until(f"{n}: another machine answers", lambda: watch.holder(address, begin)[0] not in ("", name), 60, 0.2)
        # The first answer of another machine, as the phone saw it.
        first = min(s["time"] for s in watch.lines(begin) if s["found"][address] and victim.mac not in s["found"][address])
        took.append(first - begin)
        until(f"{n}: the phone opens the app", lambda: opens(lab, address), 90, 0.2)
        opened.append(time.time() - begin)
        print(f"{n}: {name} lost power, {watch.holder(address)[0]} answers after {took[-1]:.1f} s, the app opens after {opened[-1]:.1f} s", flush=True)
        if took[-1] > 30:
            raise Failed(f"it took {took[-1]:.1f} s")
        watch.check()
        victim.start()
        until(f"{name} is up", victim.is_up, 300, 1)
        until(f"{name} takes part again", lambda: name in lab.ready_nodes() and victim.run("systemctl is-active vas", check=False).strip() == "active", 180, 1)
        # As long as it promises nothing after a start, and until the cluster saw it.
        time.sleep(20)
    watch.check()
    watch.stop()
    say(f"PASS {TIMES} times without power. Another machine answered after {min(took):.1f} to {max(took):.1f} s, and the app opened after {min(opened):.1f} to {max(opened):.1f} s")


main(test, count=3, memory=2560)
