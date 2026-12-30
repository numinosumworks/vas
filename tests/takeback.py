"""Every kind of change is made badly, and Vas is stopped by force at every moment of it.

Use on a machine of GitHub: sudo python3 tests/takeback.py target/vas

Four machines work at the same time, one for each kind of change. A fifth one is their neighbour and
stays as it is, so they do not disturb each other. On each of the four, programs with the names
`ip`, `nft`, `wg`, `systemctl` and `arping` come first in the path of Vas. They count the calls and
pass them on. At a chosen call they stop Vas, or cut the machine off. The way back does not use them.
"""
import fnmatch
import itertools
import json
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from lab import Failed, main, say, until  # noqa: E402

PROGRAM = sys.argv[1]
BACK = "/var/lib/vas/takeback"
LIMIT = 180
WRAPPER = r"""#!/bin/sh
p=$(basename "$0")
# Vas starts some programs at the same time, so the counter needs a lock.
exec 9> /lab/lock
flock 9
n=$(($(cat /lab/n) + 1))
echo $n > /lab/n
echo "$p $*" >> /lab/calls
exec 9>&-
. /lab/plan
stop() { echo "$n $p $*" > /lab/stopped; kill -KILL $PPID; exit 1; }
[ "$n" = "$STOP" ] && stop
case "$p $*" in $STOP_BEFORE) stop ;; esac
PATH=/usr/sbin:/usr/bin:/sbin:/bin "$p" "$@"
s=$?
case "$p $*" in $CUT) PATH=/usr/sbin:/usr/bin:/sbin:/bin sh -c "$HOW" ;; esac
case "$p $*" in $STOP_AFTER) stop ;; esac
exit $s
"""
# For each kind: how to make only this change needed, the last program of the change, and what goes wrong in it.
KINDS = {
    "firewall table": ("nft delete table ip vas", "nft -f*", "nft add chain ip vas input '{ type filter hook input priority 0; policy drop; }'"),
    "bridge": ("ip link set vas0 mtu 1400", "ip link set vas0 *", "ip route replace 192.168.77.0/25 dev vas0"),
    "tunnel": ("ip link set vas-wg mtu 1400", "wg syncconf*", "ip route replace 192.168.77.0/25 dev vas-wg"),
    "routes": ("ip route flush dev vas-wg", "ip route replace*", "ip route replace 192.168.77.0/25 dev vas-wg"),
}


def quote(text):
    return "'" + text.replace("'", "'\\''") + "'"


def test(lab):
    results = []

    def answers(m):
        """Whether another device at home gets an answer from SSH."""
        return lab.phone(f"curl -s --connect-timeout 1 -m 1 telnet://{m.address}:22 </dev/null | head -c 3", check=False) == "SSH"

    def picture(m):
        """All devices, addresses, routes and rules, without counters and times."""
        # Linux adds the route of a new IPv6 address only after it looked for a second owner of that address.
        until(f"{m.name}: Linux finished its new addresses", lambda: not m.run("ip -6 -o addr show tentative").strip(), 30, 0.2)
        text = m.run("ip -br link | sort; ip -4 -br addr | sort; ip route show table all | sort; nft list ruleset; wg show vas-wg allowed-ips; ip -o link show | grep -o 'vas[^ ]*: .*mtu [0-9]*' | sed 's/<.*>//'", check=False)
        return re.sub(r"counter packets \d+ bytes \d+", "", text)

    def plan(m, stop="", before="none", after="none", cut="none", how=""):
        lines = [f"STOP={quote(str(stop))}", f"STOP_BEFORE={quote(before)}", f"STOP_AFTER={quote(after)}", f"CUT={quote(cut)}", f"HOW={quote(how)}"]
        # In a test the same change comes back many times. Vas would refuse that after three times in an hour.
        m.run(f"echo 0 > /lab/n; rm -f /lab/calls /lab/stopped {BACK}/history; cat > /lab/plan", input="\n".join(lines) + "\n")

    def apply(m, wrapped=True):
        path = "/lab/bin:" if wrapped else ""
        return m.run(f"PATH={path}/usr/sbin:/usr/bin:/sbin:/bin /usr/local/bin/vas apply", check=False, timeout=170).strip()

    def good(m):
        """The normal state, which a repair by Vas must always reach."""
        m.run(f"rm -f {BACK}/history")
        said = apply(m, wrapped=False)
        if '"ok":true' not in said:
            raise Failed(f"{m.name}: a normal change does not work: {said}")
        if m.run(f"ls {BACK}/armed {BACK}/taken-back; systemctl is-active vas-takeback-wait.service", check=False).strip() != "inactive":
            raise Failed(f"{m.name}: something is left over after a normal change")

    def prepare(m):
        m.put(PROGRAM, "/usr/local/bin/vas")
        m.run("mkdir -p /lab/bin /var/lib/vas && chmod 700 /var/lib/vas")
        for p in ("ip", "nft", "wg", "systemctl", "arping"):
            m.write(f"/lab/bin/{p}", WRAPPER, "0755")
        # Rules of the owner, which nobody may touch.
        m.run("nft add table inet owner && nft add chain inet owner own '{ type filter hook input priority 5; }' && nft add rule inet owner own tcp dport 9999 drop")
        wanted(m, [])
        good(m)
        return m.run("wg show vas-wg public-key").strip()

    def wanted(m, others):
        m.write("/var/lib/vas/wanted.json", json.dumps({"v": 1, "range": f"10.42.{m.number}.0/24", "cluster": "10.42.0.0/16", "others": others}), "0600")

    def connect_pod(m):
        """A pod as Kubernetes makes one. It must stay connected, whatever happens to the changes."""
        call = "CNI_COMMAND=ADD CNI_CONTAINERID=pod CNI_NETNS=/run/netns/pod CNI_IFNAME=eth0 CNI_PATH=/opt/cni/bin /usr/local/bin/vas"
        said = json.loads(m.run(f"ip netns add pod && echo '{{\"cniVersion\":\"1.1.0\",\"name\":\"vas\",\"type\":\"vas\"}}' | {call}"))
        m.pod = said["ips"][0]["address"].split("/")[0]
        pod_answers(m, "it was connected")

    def pod_answers(m, when):
        until(f"{m.name}: the pod answers after {when}", lambda: m.run(f"ping -c 1 -W 1 {m.pod}"), 30, 0.5)

    def waiting(m):
        states = m.run("systemctl show --property=ActiveState --value vas-takeback-wait.service vas-takeback.service", check=False).split()
        return any(s in ("active", "activating") for s in states)

    def outcome(m, name, before, start):
        """The machine must answer, and look as before the change or as after a good one."""
        took = until(f"{m.name} answers after: {name}", lambda: answers(m), LIMIT, 0.5)
        total = time.monotonic() - start
        if total > LIMIT:
            raise Failed(f"{name}: it took {total:.0f} s")
        # When Vas died before it started the timer, nothing was changed yet, and Vas clears up later.
        until(f"{name}: the way back has ended", lambda: "armed" not in m.run(f"ls {BACK}") or not waiting(m), LIMIT, 1)
        if before is not None and picture(m) != before:
            raise Failed(f"{name}: the network is not as before\n--- before\n{before}\n--- now\n{picture(m)}")
        if not m.restarted:
            pod_answers(m, name)
        results.append((name, total, took))

    def one_kind(m, kind):
        spoil, last, how = KINDS[kind]
        m.restarted = False
        connect_pod(m)
        plan(m)
        m.run(spoil)
        said = apply(m)
        calls = m.run("cat /lab/calls").splitlines()
        if kind not in said or "start vas-takeback-wait.service" not in "\n".join(calls):
            raise Failed(f"{kind}: the change was not made: {said}")
        say(f"{m.name}: a change to the {kind} calls {len(calls)} programs")

        # 1. A bad change while Vas lives. It takes the change back itself.
        m.run(spoil)
        before = picture(m)
        plan(m, cut=last, how=how)
        start = time.monotonic()
        said = apply(m)
        if "CHANGE_TAKEN_BACK" not in said:
            raise Failed(f"{kind}: a bad change was not noticed: {said}")
        outcome(m, f"{kind}, bad change", before, start)
        if "CHANGE_TAKEN_BACK" not in apply(m, wrapped=False):
            raise Failed(f"{kind}: a change that cut the machine off was tried again")
        good(m)

        # 2. The same bad change, and Vas is stopped by force before each program that it calls.
        # After the last program of the change, the number of calls depends on how long the checks take.
        # So only the first checks have a number, and later moments have a name.
        changed = max(n for n, call in enumerate(calls, 1) if fnmatch.fnmatch(call, last))
        moments = [dict(stop=n) for n in range(1, changed + 4)]
        moments += [dict(before="*start vas-takeback.service"), dict(after="*start vas-takeback.service"), dict(after=last)]
        moments += [dict(before="*stop vas-takeback-wait.service"), dict(after="*stop vas-takeback-wait.service")]
        for moment in moments:
            m.run(spoil)
            before = picture(m)
            plan(m, cut=last, how=how, **moment)
            start = time.monotonic()
            said = apply(m)
            stopped = m.run("cat /lab/stopped", check=False).strip()
            if said or not stopped:
                raise Failed(f"{kind}, {moment}: Vas was not stopped: {said}")
            outcome(m, f"{kind}, stopped before or after `{stopped}`", before, start)
            good(m)

        # 3. A good change, and Vas is stopped by force at every call after the change, and around the end of the timer.
        # The number of calls differs a little each time, so it goes on until a change ends before its moment.
        named = [dict(before="*stop vas-takeback-wait.service"), dict(after="*stop vas-takeback-wait.service"), dict(before="*--property=ActiveState*")]
        late = 0
        for moment in itertools.chain(named, (dict(stop=n) for n in range(changed + 1, 200))):
            m.run(spoil)
            plan(m, **moment)
            start = time.monotonic()
            said = apply(m)
            stopped = m.run("cat /lab/stopped", check=False).strip()
            if '"ok":true' in said and "stop" in moment and late >= 8:
                break
            if said or not stopped:
                raise Failed(f"{kind}, {moment}: Vas was not stopped: {said}")
            late += 1
            outcome(m, f"{kind}, good change, stopped before or after `{stopped}`", None, start)
            good(m)

        # 4. The machine loses power in the middle of the bad change.
        m.run(spoil)
        plan(m, cut=last, how=how, after=last)
        apply(m)
        start = time.monotonic()
        m.kill()
        # The namespace of the pod is gone after a restart, as every pod is.
        m.restarted = True
        m.start()
        until(f"{m.name} is up", m.is_up, LIMIT, 1)
        outcome(m, f"{kind}, loses power", None, start)
        if "taken-back" not in m.run(f"ls {BACK}"):
            raise Failed(f"{kind}: the way back did not run after the restart")
        good(m)
        connect_pod(m)
        say(f"PASS {kind}: {len(moments)} moments of a bad change and {late} of a good one")

    keys = lab.each(prepare)
    *tested, quiet = lab.machines

    def entry(o):
        return {"name": o.name, "address": o.address, "range": f"10.42.{o.number}.0/24", "key": keys[o.number - 1]}
    for m in tested:
        wanted(m, [entry(quiet)])
    wanted(quiet, [entry(m) for m in tested])
    lab.each(good)
    for m in tested:
        m.run(f"ping -c 1 -W 5 -I 10.42.{m.number}.1 10.42.{quiet.number}.1")
    say("PASS four machines reach the bridge of the fifth through the tunnel")

    # A rule of somebody else, added while the change waits for the timer, must stay.
    m = lab.machines[0]
    spoil, last, how = KINDS["firewall table"]
    m.run(spoil)
    plan(m, cut=last, how=how, after=last)
    apply(m)
    m.run("nft add rule inet owner own tcp dport 9998 drop")
    device = m.run(f"ip -o -4 addr show | grep 'inet {m.address}/'").split()[1]
    m.run(f"ip addr add 192.168.77.201/32 dev {device} && ip route add 198.51.100.0/24 dev {device}")
    # Another program can reload systemd all the time, such as while it installs packages.
    until("the way back has run", lambda: "armed" not in m.run(f"systemctl daemon-reload; ls {BACK}"), LIMIT, 5)
    if "9998" not in m.run("nft list table inet owner") or "9999" not in m.run("nft list table inet owner"):
        raise Failed("a rule of the owner is gone")
    if "192.168.77.201/32" not in m.run("ip addr") or "198.51.100.0/24" not in m.run("ip route"):
        raise Failed("an address or a route of the owner is gone")
    m.run(f"ip addr del 192.168.77.201/32 dev {device} && ip route del 198.51.100.0/24 dev {device}")
    good(m)
    say("PASS a rule, an address and a route that the owner added in the meantime are still there, and reloads of systemd do not delay the way back")

    # Somebody kills the program that waits.
    m.run(spoil)
    plan(m, cut=last, how=how, after=last)
    apply(m)
    m.run("systemctl kill --signal=KILL vas-takeback-wait.service")
    until("the way back has run at once", lambda: "armed" not in m.run(f"ls {BACK}"), 30, 1)
    good(m)
    say("PASS when the waiting program is killed, the way back runs at once")

    # A change that keeps everything alive for this machine itself, but nobody gets in with SSH any more.
    quiet.run("systemd-run --collect --unit=vas-asked --setenv=PATH=/usr/sbin:/usr/bin:/sbin:/bin /usr/local/bin/vas serve")
    until("the fifth machine answers questions", lambda: ":984 " in quiet.run("ss -H -l -u -n"), 30, 1)
    m.run(spoil)
    block = "nft add table inet lab; nft add chain inet lab in '{ type filter hook input priority 0; }'; nft add rule inet lab in iifname != lo ct state new tcp dport 22 drop"
    plan(m, cut=last, how=block)
    said = apply(m)
    if "CHANGE_TAKEN_BACK" not in said or "SSH here, seen from" not in said or "the router" in said:
        raise Failed(f"nobody could get in with SSH any more, and Vas did not notice: {said}")
    m.run("nft delete table inet lab")
    quiet.run("systemctl stop vas-asked")
    good(m)
    say("PASS a change after which only SSH from outside fails is noticed with the help of another machine, and taken back")

    # With threads, one failure must not hide the others.
    failures = []

    def work(pair):
        try:
            one_kind(*pair)
        except Exception as e:
            failures.append(f"{pair[1]}: {e}")
            m = pair[0]
            shown = "date; cat /proc/uptime /lab/n /lab/stopped /lab/calls; ls -l --full-time /var/lib/vas/takeback; systemctl show vas-takeback-wait.service vas-takeback.service; journalctl --no-pager -o short-precise -n 80 -u vas-takeback-wait.service -u vas-takeback.service"
            try:
                print(f"--- {pair[1]} on {m.name} failed: {e}\n{m.run(shown, check=False, timeout=60)}", flush=True)
            except Exception as again:  # noqa: BLE001
                print(f"--- {pair[1]} on {m.name} failed: {e}, and it says nothing: {again}", flush=True)
    lab.each(work, list(zip(tested, KINDS)))
    for name, total, _ in sorted(results, key=lambda r: -r[1])[:12]:
        print(f"{total:6.1f} s  {name}")
    if failures:
        raise Failed("\n\n".join(failures))
    say(f"PASS {len(results)} bad or interrupted changes. The machine always answered again, after {max(r[1] for r in results):.0f} s at most")


main(test, count=5, memory=1024)
