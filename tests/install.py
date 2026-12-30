"""Installs Vas in the place of Flannel and ServiceLB, changes its version and removes it again.

Use: sudo python3 tests/install.py FOLDER, with the releases of tools/make-test-releases.sh
"""
import collections
import json
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import accept, given, set_range, waiting, web  # noqa: E402
from lab import Failed, main, say, until  # noqa: E402

RELEASES = pathlib.Path(sys.argv[1])
FIRST, LAST = "192.168.77.240", "192.168.77.245"
# Traefik already has port 80.
PORT = 8088
# What differs for the same pods and services: addresses of pods, and names made from them or by chance.
CHANGES = [(r"10\.42\.\d+\.\d+", "POD"), (r"\b(KUBE-(?:SEP|POD-FW|SRC|DST|NWPLCY|SVC|EXT|SVL|FW)|CNI-(?:DN|SN))-\w+", r"\1-X"), (r"svclb-[\w-]+", "svclb-X"),
           (r"counter packets \d+ bytes \d+", "counter"), (r"probability [\d.]+|numgen random mod \d+ < \d+", "chance"), (r"veth\w+", "veth"), (r'id: \\?"\w+\\?"', "id"), (r"helm-install-[\w-]+", "helm")]


def rules(m):
    """Every firewall rule with its table and chain, how often it is there, and the policies."""
    found, table, chain = collections.Counter(), "", ""
    for line in m.run("nft -nn list ruleset 2>/dev/null").splitlines():
        for pattern, word in CHANGES:
            line = re.sub(pattern, word, line)
        words = line.split()
        if words[:1] == ["table"]:
            table = " ".join(words[1:3])
        elif words[:1] in (["chain"], ["set"], ["map"]):
            chain = words[1]
        elif words and words != ["}"]:
            found[f"{table} {chain}: {' '.join(words)}"] += 1
    return found


def network(m):
    """Devices, addresses and routes, without those that come and go with pods."""
    links = sorted(x["ifname"] for x in json.loads(m.run("ip -j link")) if not x["ifname"].startswith("veth"))
    addresses = sorted(f"{x['ifname']} {a['local']}/{a['prefixlen']}" for x in json.loads(m.run("ip -j -4 addr")) for a in x["addr_info"])
    routes = sorted(re.sub(r" (proto|metric|linkdown).*", "", line.strip()) for line in m.run("ip -4 route").splitlines())
    return links, addresses, routes


def files(m):
    """Every file where an installation could leave something, with its checksum or its link."""
    # Programs of the system keep an older copy of the lists of users and groups.
    changing = r"/etc/(group|gshadow|passwd|shadow|subuid|subgid)-$|/etc/ld.so.cache$"
    listed = m.run("cd / && find /etc /opt /usr/local /root ! -type d ! -path '/root/releases/*' -printf '%p %l ' \\( -type f -exec sha256sum {} \\; -o -printf '\\n' \\)", timeout=300)
    folders = m.run("find /etc /opt /usr/local -type d; ls -d /var/lib/* /run/vas* 2>/dev/null; getent group", check=False)
    return sorted(x for x in (listed + folders).splitlines() if not re.search(changing, x.split(" ")[0]))


def picture(m):
    return {"rules": rules(m), "network": network(m), "files": files(m)}


def double_rules(m, before):
    """The rules of portmap that are there more often than before, each one exactly the same as another."""
    if not any("CNI-HOSTPORT" in x for x in rules(m) - before):
        return []
    found = collections.Counter(x for x in m.run("iptables -w -t nat -S").splitlines() if x.startswith("-A") and re.search(r"CNI-HOSTPORT-(DNAT|MASQ|SETMARK)", x))
    return [x for x, n in found.items() for _ in range(n - 1)]


def difference(before, now):
    lines = [f"rule gone: {k}" for k in (before["rules"] - now["rules"])] + [f"rule new: {k}" for k in (now["rules"] - before["rules"])]
    lines += [f"file gone: {x}" for x in set(before["files"]) - set(now["files"])] + [f"file new: {x}" for x in set(now["files"]) - set(before["files"])]
    if before["network"] != now["network"]:
        lines += [f"network before: {before['network']}", f"network now: {now['network']}"]
    return lines


def same(m, before, when):
    """Waits until the machine is as before, because k3s needs time for its rules."""
    last = []

    def is_same():
        last[:] = difference(before[m.name], picture(m))
        return not last
    try:
        until(f"{m.name} is as before {when}", is_same, 240, 5)
    except Failed as e:
        packages = m.run("tail -n 25 /var/log/apt/history.log; journalctl --no-pager -n 15 -u 'apt-daily*'", check=False)
        raise Failed(f"{e}\n" + "\n".join(last[:60]) + f"\n{packages}") from None


def vas(m, command):
    return json.loads(m.run(f"vas {command} --json", check=False, timeout=1200) or "{}")


def do(m, command):
    """Looks at the preview, and then confirms it."""
    seen = vas(m, command)
    if not seen.get("confirm"):
        raise Failed(f"{m.name}: vas {command} gave no preview: {seen}")
    return vas(m, f"{command} --confirm {seen['confirm']}")


def done(m, command):
    said = do(m, command)
    if not said["ok"] or not said.get("changed"):
        raise Failed(f"{m.name}: vas {command}: {said}")


def test(lab):
    a, b = lab.machines
    lab.put_k3s()
    # Rules of the owner, and of Docker, which also refuses by default what goes through the machine.
    lab.each(lambda m: m.run("DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends docker.io iptables && systemctl enable --now docker", timeout=600))
    # Debian changes its packages by itself once a day, at a time by chance. Not between the two pictures.
    lab.each(lambda m: m.run("systemctl disable --now apt-daily.timer apt-daily-upgrade.timer; systemctl stop apt-daily.service apt-daily-upgrade.service", check=False, timeout=300))
    # The service of this timer runs at each full hour until it worked once, and then switches its own timer off.
    lab.each(lambda m: m.run("systemctl disable --now apt-listchanges.timer; systemctl stop apt-listchanges.service", check=False, timeout=300))
    for m in lab.machines:
        m.write("/etc/owner.nft", "table inet owner { chain in { type filter hook input priority 5; policy accept; tcp dport 9999 drop; }; }\n")
        m.write("/etc/systemd/system/owner-rules.service", "[Unit]\nAfter=docker.service\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=nft -f /etc/owner.nft\nExecStart=iptables -A INPUT -p tcp --dport 9998 -m comment --comment owner -j DROP\n[Install]\nWantedBy=multi-user.target\n")
        m.run("systemctl enable --now owner-rules")
        if "DOCKER" not in m.run("iptables -S"):
            raise Failed("Docker made no rules, so the test would not see a change to them")
    lab.start_k3s("disable: [metrics-server]")
    until("the nodes are ready", lambda: len(lab.ready_nodes()) == 2, 300, 2)
    a.kubectl("apply -f -", input=web(lab.busybox(), ["web1"], ports=[{"port": PORT, "targetPort": 8080}]).replace("mkdir /www;", "mkdir /www; dd if=/dev/zero of=/www/big bs=1M count=64 2>/dev/null;"))

    def pods():
        """The pods that stay the same ones, so not those of jobs and of ServiceLB."""
        return {p["metadata"]["name"]: p for p in a.get("pods -A")["items"] if p["metadata"].get("ownerReferences", [{}])[0].get("kind") != "Job" and "svclb" not in p["metadata"]["name"]}

    def ready():
        found = a.get("pods -A")["items"]
        return all(p["status"]["phase"] == "Succeeded" or any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", [])) for p in found) and any(n.startswith("traefik") for n in pods())

    def works():
        """Pods of both machines answer from both machines, and names work."""
        web_pods = {n: p["status"].get("podIP") for n, p in pods().items() if n.startswith("web-")}
        return len(web_pods) == 2 and all(web_pods.values()) and all("app-on-" in m.run(f"curl -s -m 3 http://{ip}:8080/", check=False) for m in lab.machines for ip in web_pods.values()) \
            and all("app-on-" in a.kubectl(f"exec {n} -- wget -qO- -T 5 http://web1.default.svc.cluster.local:{PORT}/", check=False) for n in web_pods)

    def opens():
        address = given(a, ["web1"]).get("web1")
        return address and "app-on-" in lab.phone(f"curl -s -m 2 http://{address}:{PORT}/", check=False) and address

    until("k3s runs its own apps", ready, 400, 3)
    until("the app answers with Flannel", works, 120, 3)
    until("ServiceLB opens the app for the phone", opens, 120, 3)
    time.sleep(30)
    before = {m.name: picture(m) for m in lab.machines}
    names = set(pods())
    say(f"k3s runs with Flannel, ServiceLB, Traefik, Docker and rules of the owner, with {len(names)} pods and {sum(before['m1']['rules'].values())} rules on m1")

    # Install. It changes no network.
    for m in lab.machines:
        for file in RELEASES.iterdir():
            m.put(file, f"/root/releases/{file.name}", "0644")
        m.run("cd /root/releases && cp first.release changed.release && printf x >> changed.release && sed '2s/0.1.0/0.1.9/' first.release > renamed.release")
        for bad in ("changed", "renamed"):
            said = m.run(f"sh /root/releases/install.sh --file /root/releases/{bad}.release 2>&1; ls /usr/local/bin/vas /var/lib/vas 2>&1", check=False)
            if "was not installed" not in said or said.count("No such file") != 2:
                raise Failed(f"a {bad} release: {said}")
        m.run("sh /root/releases/install.sh --file /root/releases/first.release", timeout=180)
        now = picture(m)
        if now["network"] != before[m.name]["network"] or any("vas" in x for x in now["rules"]):
            raise Failed(f"installing changed the network: {difference(before[m.name], now)[:20]}")
    say("PASS install.sh refuses a changed release, and installing changes no network")
    said = set_range(a, FIRST, LAST)
    if not said["ok"]:
        raise Failed(f"the range is refused before the switch: {said}")

    # A preview changes nothing, and the other machine waits for the first.
    seen = vas(a, "on")
    if not seen.get("confirm") or "vas-system" in a.kubectl("get namespaces") or a.run("ls /etc/rancher/k3s/config.yaml.d", check=False).strip():
        raise Failed(f"the preview: {seen}")
    if not any("Nekyia" in line for line in seen["effects"]["lines"]):
        raise Failed(f"the preview does not say what Nekyia needs: {seen}")
    if vas(a, "on --confirm 0123456789abcdef").get("code") != "PREVIEW_OUTDATED" or vas(b, "on").get("ok"):
        raise Failed("the switch began without a right confirmation")

    def back_to_flannel(m, when):
        until(f"Flannel is back on {m.name} {when}", lambda: "cni0" in network(m)[0] and "vas0" not in network(m)[0], 400, 3)
        until(f"the app answers {when}", lambda: ready() and works(), 400, 3)
        if set(pods()) != names:
            raise Failed(f"pods were made or lost: {set(pods()) ^ names}")

    # The machine loses power in the middle of the switch.
    a.spawn(f"vas on --confirm {seen['confirm']}")
    until("the switch is at work", lambda: a.run("ls /etc/cni/net.d/10-vas.conflist", check=False), 60, 0.3)
    time.sleep(15)
    a.kill()
    a.start()
    until("m1 is up again", a.is_up, 300, 2)
    until("the way back ended", lambda: a.run("ls /usr/local/lib/vas/back/switch.done", check=False), 600, 3)
    back_to_flannel(a, "after losing power in the switch")
    say("PASS the machine lost power in the switch, and went back to Flannel by itself")
    # portmap of k3s looks for its rules and then adds them, without a lock. Two pods that start together
    # after a boot can both add one. Only such a second rule is removed here, and it is shown. The
    # comparison at the end stays exact.
    for rule in double_rules(a, before["m1"]["rules"]):
        say(f"after the boot this rule of portmap was there twice: {rule}")
        a.run(f"iptables -w -t nat {rule.replace('-A', '-D', 1)}")

    # A switch whose check fails, because a program that Vas needs is broken.
    a.run("cp -a /usr/bin/wg /root/wg && rm /usr/bin/wg && printf '#!/bin/sh\\n[ \"$1\" = --version ]\\n' > /usr/bin/wg && chmod 755 /usr/bin/wg")
    said = do(a, "on")
    a.run("cp -a /root/wg /usr/bin/wg.new && mv /usr/bin/wg.new /usr/bin/wg && rm /root/wg")
    if said.get("code") != "CHANGE_TAKEN_BACK" or "Everything is as before" not in said["cause"]:
        raise Failed(f"a switch that cannot work: {said}")
    back_to_flannel(a, "after a switch that failed")
    say(f"PASS a switch that cannot work is undone: {said['cause'][:200]}")

    # The switch.
    begin = time.time()
    done(a, "on")
    b.write("/root/access.yaml", a.run("cat /var/lib/vas/access.yaml"), "0600")
    done(b, "on --config /root/access.yaml")
    b.run("rm /root/access.yaml")
    until("each machine waits for the owner", lambda: waiting(a) == {"m2"} and waiting(b) == {"m1"}, 120, 2)
    accept(a, "m2")
    accept(b, "m1")
    until("the app answers with Vas", lambda: ready() and works(), 400, 3)
    for m in lab.machines:
        links, now = network(m)[0], rules(m)
        if "vas0" not in links or "vas-wg" not in links or any(x.startswith("flannel") or x == "cni0" for x in links) or any("FLANNEL" in x for x in now):
            raise Failed(f"Flannel is still on {m.name}: {links}")
        gone = [x for x in before[m.name]["rules"] - now if "DOCKER" in x or "owner" in x or "9998" in x or "policy" in x]
        if gone:
            raise Failed(f"rules of others are gone on {m.name}: {gone}")
    if set(pods()) != names:
        raise Failed(f"pods were made or lost: {set(pods()) ^ names}")
    until("the service has a home address", lambda: opens() and FIRST <= opens() <= LAST, 120, 2)
    say(f"PASS Vas took the place of Flannel and ServiceLB in {time.time() - begin:.0f} s. All {len(names)} pods are the same ones, and the rules of Docker and the owner did not change")

    # Versions. One download runs all the time, through the tunnel.
    far = next(p["status"]["podIP"] for n, p in pods().items() if n.startswith("web-") and p["spec"]["nodeName"] == "m1")
    long = b.spawn(f"curl -sS --limit-rate 40k -o /dev/null http://{far}:8080/big")
    was = {k: vas(a, "status")[k] for k in ("machine", "range_first", "range_last", "pods_here")}

    def now_runs(version, when):
        s = vas(a, "status")
        if s.get("version") != version or {k: s[k] for k in was} != was or not works() or long.poll() is not None:
            raise Failed(f"{when}: {s}, download {long.poll()}")

    for broken in ("ends", "silent", "forgets"):
        said = do(a, f"upgrade --file /root/releases/{broken}.release")
        if said.get("code") != "CHANGE_TAKEN_BACK":
            raise Failed(f"upgrade to {broken}: {said}")
        until("the version before answers", lambda: vas(a, "status").get("version") == "0.1.0", 60, 1)
        now_runs("0.1.0", f"after the broken version {broken}")
        say(f"PASS the broken version {broken} was undone: {said['cause'][:160]}")
    # The upgrade itself is stopped by force in the middle.
    seen = vas(a, "upgrade --file /root/releases/silent.release")
    a.spawn(f"vas upgrade --file /root/releases/silent.release --confirm {seen['confirm']}")
    time.sleep(8)
    a.run("pkill -KILL -f '[v]as upgrade --file'")
    until("the way back brought the version before back", lambda: vas(a, "status").get("version") == "0.1.0", 300, 3)
    now_runs("0.1.0", "after an upgrade that was stopped by force")
    for m in lab.machines:
        done(m, "upgrade --file /root/releases/second.release")
    now_runs("0.2.0", "after the upgrade")
    if vas(a, "upgrade --file /root/releases/first.release").get("code") != "RELEASE_INVALID":
        raise Failed("an older release is taken as an upgrade")
    done(a, "rollback")
    now_runs("0.1.0", "after the rollback")
    long.kill()
    say("PASS upgrade and rollback, and an upgrade that was stopped by force went back. One download through the tunnel ran all the time")

    # Off, on again, and uninstall.
    for m in lab.machines:
        done(m, "off")
    for m in lab.machines:
        back_to_flannel(m, "after off")
    until("ServiceLB opens the app again", lambda: opens() in (a.address, b.address), 120, 3)
    for m in lab.machines:
        now = {**picture(m), "files": before[m.name]["files"]}
        if any("vas" in x for x in now["rules"]) or now["network"] != before[m.name]["network"]:
            raise Failed(f"after off on {m.name}: {difference(before[m.name], now)[:40]}")
    say("PASS off gives the network back to k3s")
    done(a, "on")
    for m in lab.machines:
        done(m, "uninstall")
        m.run("rm -r /root/releases")
    for m in lab.machines:
        back_to_flannel(m, "after uninstall")
    until("the account is gone", lambda: not re.search(r"/vas(-system)?$", a.kubectl("get namespaces,clusterroles,clusterrolebindings -o name"), re.M), 90, 3)
    for m in lab.machines:
        same(m, before, "after uninstall")
    say("PASS uninstall leaves nothing. The rules of k3s, Docker and the owner, and all devices, routes and files are the same as before")


main(test, count=2, memory=4096)
