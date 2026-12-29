"""Installs, upgrades and removes Vas on every supported system, in containers with systemd and without a cluster.

Use: sudo python3 tests/systems.py FOLDER, with the releases of tools/make-test-releases.sh
"""
import json
import os
import re
import subprocess
import sys
import time

SYSTEMS = ["debian:12", "debian:13", "ubuntu:24.04", "ubuntu:26.04"]
PACKAGES = "nftables wireguard-tools iputils-arping iproute2 openssl python3"


class Failed(Exception):
    pass


def sh(command, check=True, timeout=600):
    done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    if check and done.returncode:
        raise Failed(f"{command}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout + done.stderr


def inside(command, check=True):
    return sh(["docker", "exec", "system", "sh", "-c", command], check)


def picture():
    """Files, users, services, devices and rules, without the older copies that programs of the system keep."""
    said = inside("find /etc /opt /usr/local /var/lib /root ! -path '/var/lib/systemd/*' ! -path '/etc/*-' -printf '%p %y %m %U %l\\n'; cat /etc/passwd /etc/group; systemctl list-unit-files --no-legend; ip -o link; nft list ruleset; ls /run | grep vas", check=False)
    return sorted(re.sub(r" state \w+| qdisc \w+", "", line) for line in said.splitlines())


def vas(command):
    return json.loads(sh(["docker", "exec", "system", "sh", "-c", f"vas {command} --json 2>/dev/null"], check=False, timeout=400) or "{}")


def confirmed(command):
    seen = vas(command)
    if not seen.get("confirm") or seen.get("changed"):
        raise Failed(f"{command} has no preview: {seen}")
    return vas(f"{command} --confirm {seen['confirm']}")


def expect(what, is_right, said=""):
    if not is_right:
        raise Failed(f"{what}: {said}")


def test():
    before = picture()
    expect("another user cannot install", "administrator" in inside("setpriv --reuid=65534 --clear-groups sh /releases/install.sh --file /releases/first.release", check=False))
    for change in ("printf x >> /tmp/bad", "sed -i '2s/0.1.0/0.1.9/' /tmp/bad", "sed -i '6s/ ...../ AAAAA/' /tmp/bad", "head -c 5000 /tmp/bad > /tmp/short; mv /tmp/short /tmp/bad"):
        said = inside(f"cp /releases/first.release /tmp/bad; {change}; sh /releases/install.sh --file /tmp/bad", check=False)
        expect(f"a release after {change}", "was not installed" in said and picture() == before, said)
    said = inside("mv $(command -v arping) /tmp/arping; sh /releases/install.sh --file /releases/first.release; mv /tmp/arping /usr/bin/arping", check=False)
    expect("without arping it names the package", "PROGRAM_MISSING" in said and "iputils-arping" in said and picture() == before, said)

    inside("sh /releases/install.sh --file /releases/first.release")
    s = vas("status")
    expect("the service answers", s.get("version") == "0.1.0", s)
    expect("the service starts with the system", inside("systemctl is-enabled vas").strip() == "enabled")
    expect("there is no cluster to switch", vas("on").get("code") == "NOT_READY")
    expect("nothing to turn off", vas("off").get("ok") and not vas("off").get("changed"))
    expect("no version before", vas("rollback").get("code") == "NO_VERSION_BEFORE")
    for broken in ("ends", "silent"):
        said = confirmed(f"upgrade --file /releases/{broken}.release")
        expect(f"the version {broken} is undone", said.get("code") == "CHANGE_TAKEN_BACK", said)
        time.sleep(3)
        expect("the version before runs", vas("status").get("version") == "0.1.0")
    expect("the stop refuses an upgrade", vas("pause")["ok"] and vas("upgrade --file /releases/second.release").get("code") == "CHANGES_PAUSED" and confirmed("resume").get("changed"))
    said = confirmed("upgrade --file /releases/second.release")
    expect("the upgrade", said.get("changed") and vas("status").get("version") == "0.2.0", said)
    said = confirmed("rollback")
    expect("the rollback", said.get("changed") and vas("status").get("version") == "0.1.0", said)
    said = confirmed("uninstall")
    expect("the uninstall", said.get("changed"), said)
    now = picture()
    expect("nothing is left", now == before, f"new {sorted(set(now) - set(before))[:20]}, gone {sorted(set(before) - set(now))[:20]}")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        sys.exit("This runs only on GitHub's machines.")
    failed = []
    sh(["modprobe", "wireguard"], check=False)
    for system in SYSTEMS:
        try:
            text = f"FROM {system}\nRUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends systemd systemd-sysv dbus kmod util-linux {PACKAGES} > /dev/null\nCMD [\"/sbin/init\"]\n"
            subprocess.run(["docker", "build", "--quiet", "--tag", "vas-system", "-"], input=text, text=True, check=True, timeout=900)
            sh(["docker", "run", "--detach", "--name", "system", "--privileged", "--cgroupns=private", "--network", "none", "--tmpfs", "/run", "--tmpfs", "/tmp", "--volume", "/lib/modules:/lib/modules:ro", "vas-system"])
            sh(["docker", "cp", sys.argv[1], "system:/releases"])
            end = time.time() + 120
            while inside("systemctl is-system-running", check=False).strip() not in ("running", "degraded"):
                expect(f"{system} starts", time.time() < end)
                time.sleep(1)
            time.sleep(5)
            test()
            print(f"PASS {system}: install, damaged releases, broken upgrades, upgrade, rollback, uninstall, and the same files as before", flush=True)
        except Exception as e:  # noqa: BLE001
            failed.append(system)
            print(f"FAIL {system}: {e}\n{sh(['docker', 'exec', 'system', 'journalctl', '--no-pager', '-n', '60'], check=False)}", flush=True)
        sh(["docker", "rm", "--force", "system"], check=False)
    if failed:
        sys.exit(f"failed on {failed}")


main()
