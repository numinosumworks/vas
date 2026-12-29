"""Three small machines with a home network of their own, for tests on GitHub's machines.

There are two kinds. `vm` uses virtual machines with QEMU and KVM. `box` uses containers with systemd,
which are separate network namespaces on one kernel. Both are joined by the bridge `home0`, on which
this computer is the router, and a namespace `phone` is another device at home.

It changes the network of the computer that it runs on, so it refuses to run outside GitHub Actions.
"""
import json
import os
import pathlib
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROUTER = "192.168.77.1"
PHONE = "192.168.77.50"
PACKAGES = "nftables wireguard-tools iputils-arping iputils-ping iproute2 iperf3 tcpdump curl python3 openssl procps openssh-server ca-certificates".split()
DEBIAN = "https://cloud.debian.org/images/cloud/trixie/20261217-2695/debian-13-genericcloud-amd64-20261217-2695.qcow2"
DEBIAN_SHA512 = "95353a3ba8480eb3560ccbb6cff82738d9d0fb066cc30fff9ce8d6978468f8cb82d5b935b8f150d3f481f33dba62be6b2236e7a79111e33569762269867a2e42"
K3S = "https://github.com/k3s-io/k3s/releases/download/v1.37.4%2Bk3s1"
K3S_INSTALL = "https://raw.githubusercontent.com/k3s-io/k3s/v1.37.4%2Bk3s1/install.sh"
SHA256 = {
    "install.sh": "ed01f89fd977bf20ac1516bbebf8370bf3ddbaa55dac8aba610956a4c78cc00b",
    "k3s": "ad6b0a993104a25431e33689048daa021c446e0dbe084da22ab3efe4cea65107",
    "k3s-airgap-images-amd64.tar.zst": "9bd1081c012605c23abab108706f6b6e6a21901018c7525ae189893dbfe7dc08",
    "k3s-arm64": "01b36617b995c4f796072a711c52eb82631cb7340e0de07884b80ff6125118f0",
    "k3s-airgap-images-arm64.tar.zst": "4aa44e292d7f1cc3b55d9f1973dee4112302915a43f65c336ed9ae3ca021120a",
}
# The images of k3s hold a busybox, so tests need no other download.
BUSYBOX = "docker.io/rancher/mirrored-library-busybox"


class Failed(Exception):
    pass


def say(text):
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


def sh(command, check=True, timeout=600, input=None):
    """Runs a command on this computer. A list runs as it is, a string runs in a shell."""
    done = subprocess.run(command, shell=isinstance(command, str), capture_output=True, text=True, timeout=timeout, input=input)
    if check and done.returncode != 0:
        raise Failed(f"{command}\nstatus {done.returncode}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout


def fetch(url, to, sha, kind="sha256"):
    if not to.exists():
        part = pathlib.Path(f"{to}.part")
        sh(["curl", "-fsSL", "--retry", "5", "-o", str(part), url], timeout=900)
        found = sh([f"{kind}sum", str(part)]).split()[0]
        if found != sha:
            raise Failed(f"{url} has the checksum {found}")
        part.rename(to)
    return to


def until(what, test, seconds, pause=1.0):
    """Waits until `test()` is true, and returns how long that took."""
    start = time.monotonic()
    last = None
    while time.monotonic() - start < seconds:
        try:
            if test():
                return time.monotonic() - start
        except (Failed, subprocess.TimeoutExpired) as e:
            last = e
        time.sleep(pause)
    raise Failed(f"not within {seconds} s: {what}. {last or ''}")


class Machine:
    def __init__(self, lab, number):
        self.lab, self.number = lab, number
        self.name = f"m{number}"
        self.address = f"192.168.77.{10 + number}"
        self.mac = f"52:54:00:77:00:{10 + number}"

    def run(self, command, check=True, timeout=120, input=None):
        """Runs a command in a shell on the machine, on a way that no network rule can cut."""
        done = subprocess.run(self.way(command), capture_output=True, text=True, timeout=timeout, input=input)
        if check and done.returncode != 0:
            raise Failed(f"{self.name}: {command}\nstatus {done.returncode}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
        return done.stdout

    def spawn(self, command):
        return subprocess.Popen(self.way(command), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def write(self, path, text, mode="0644"):
        self.run(f"mkdir -p $(dirname {path}) && cat > {path} && chmod {mode} {path}", input=text)

    def kubectl(self, args, input=None, check=True, timeout=120):
        # With its own cache, so a new file in /root comes from the program that is tested.
        return self.run(f"k3s kubectl --cache-dir=/run/lab-kubectl {args}", input=input, check=check, timeout=timeout)

    def get(self, args):
        return json.loads(self.kubectl(f"get {args} -o json"))


class Vm(Machine):
    def way(self, command):
        w = self.lab.work
        return ["ssh", "-q", "-i", f"{w}/key", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=5", "-o", "ServerAliveInterval=5",
                "-o", f"ProxyCommand=socat - VSOCK-CONNECT:{100 + self.number}:2222", "-o", "ControlMaster=auto", "-o", f"ControlPath={w}/ssh-{self.name}", "-o", "ControlPersist=120", f"root@{self.name}", command]

    def prepare(self):
        w = self.lab.work
        sh(f"ip tuntap add {self.name} mode tap && ip link set {self.name} master home0 up")
        sh(f"qemu-img create -q -f qcow2 -F qcow2 -b {self.lab.image} {w}/{self.name}.qcow2 20G")
        key = pathlib.Path(f"{w}/key.pub").read_text().strip()
        # SSH over a channel of the virtual machine, so that a test can look when the network is cut.
        user = {
            "hostname": self.name, "disable_root": False, "users": [{"name": "root", "ssh_authorized_keys": [key]}],
            "package_update": True, "packages": PACKAGES,
            "write_files": [
                {"path": "/etc/systemd/system/lab-ssh.socket", "content": "[Socket]\nListenStream=vsock::2222\nAccept=yes\nMaxConnections=64\nTriggerLimitIntervalSec=0\n[Install]\nWantedBy=sockets.target\n"},
                {"path": "/etc/systemd/system/lab-ssh@.service", "content": "[Service]\nExecStart=-/usr/sbin/sshd -i\nStandardInput=socket\n"},
            ],
            "runcmd": ["systemctl enable --now lab-ssh.socket", "touch /var/lab-ready"],
        }
        pathlib.Path(f"{w}/{self.name}.user").write_text("#cloud-config\n" + json.dumps(user))
        net = {"version": 2, "ethernets": {"home": {"match": {"macaddress": self.mac}, "set-name": "eth0", "addresses": [f"{self.address}/24"], "routes": [{"to": "default", "via": ROUTER}], "nameservers": {"addresses": ["8.8.8.8", "1.1.1.1"]}}}}
        pathlib.Path(f"{w}/{self.name}.net").write_text(json.dumps(net))
        sh(f"cloud-localds --network-config={w}/{self.name}.net {w}/{self.name}.iso {w}/{self.name}.user")

    def start(self):
        w = self.lab.work
        sh(["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-smp", "2", "-m", str(self.lab.memory), "-display", "none", "-daemonize", "-pidfile", f"{w}/{self.name}.pid", "-serial", f"file:{w}/{self.name}.console",
            "-drive", f"file={w}/{self.name}.qcow2,if=virtio,cache=writeback", "-drive", f"file={w}/{self.name}.iso,if=virtio,format=raw,readonly=on",
            "-netdev", f"tap,id=home,ifname={self.name},script=no,downscript=no,vhost=on", "-device", f"virtio-net-pci,netdev=home,mac={self.mac}",
            "-device", f"vhost-vsock-pci,guest-cid={100 + self.number}"])

    def is_up(self):
        return self.run("test -e /var/lab-ready && systemctl is-system-running || true", timeout=15).strip() in ("running", "degraded")

    def kill(self):
        """Loses power."""
        pid = pathlib.Path(f"{self.lab.work}/{self.name}.pid").read_text().strip()
        sh(["kill", "-KILL", pid])
        until(f"{self.name} is off", lambda: not os.path.exists(f"/proc/{pid}"), 10, 0.05)
        pathlib.Path(f"{self.lab.work}/ssh-{self.name}").unlink(missing_ok=True)

    def put(self, path, to, mode="0755"):
        with open(path, "rb") as f:
            subprocess.run(self.way(f"mkdir -p $(dirname {to}) && cat > {to}.part && chmod {mode} {to}.part && mv {to}.part {to}"), stdin=f, check=True, timeout=300)


class Box(Machine):
    def way(self, command):
        return ["docker", "exec", "-i", self.name, "sh", "-c", command]

    def prepare(self):
        sh(["docker", "create", "--name", self.name, "--hostname", self.name, "--privileged", "--cgroupns=private", "--network", "none", "--tmpfs", "/run", "--tmpfs", "/tmp",
            "--volume", "/lib/modules:/lib/modules:ro", "--volume", "/var/lib/rancher", "--volume", "/var/lib/kubelet", "lab-box"])

    def start(self):
        sh(["docker", "start", self.name])
        pid = sh(["docker", "inspect", "-f", "{{.State.Pid}}", self.name]).strip()
        sh(f"ip link del {self.name}", check=False)
        sh(f"ip link add {self.name} type veth peer name eth0 netns {pid} address {self.mac} && ip link set {self.name} master home0 up")
        inside = f"nsenter -t {pid} -n"
        sh(f"{inside} ip addr add {self.address}/24 dev eth0 && {inside} ip link set lo up && {inside} ip link set eth0 up && {inside} ip route add default via {ROUTER}")
        sh(["docker", "exec", self.name, "mount", "--make-rshared", "/"])

    def is_up(self):
        return self.run("systemctl is-system-running || true", timeout=15).strip() in ("running", "degraded")

    def kill(self):
        sh(["docker", "kill", "-s", "KILL", self.name])

    def put(self, path, to, mode="0755"):
        self.run(f"mkdir -p $(dirname {to})")
        with open(path, "rb") as f:
            subprocess.run(self.way(f"cat > {to}.part && chmod {mode} {to}.part && mv {to}.part {to}"), stdin=f, check=True, timeout=300)


class Lab:
    def __init__(self, kind=None, count=3, memory=2560):
        if os.environ.get("GITHUB_ACTIONS") != "true" or os.geteuid() != 0:
            sys.exit("This changes the network of the computer. It runs only on GitHub's machines, as root.")
        self.kind = kind or os.environ.get("LAB_KIND") or ("vm" if os.path.exists("/dev/kvm") else "box")
        self.memory, self.cuts = memory, set()
        self.work = pathlib.Path("/lab")
        self.work.mkdir(exist_ok=True)
        self.arch = "arm64" if os.uname().machine == "aarch64" else "amd64"
        say(f"LAB kind={self.kind} machines={count} processor={self.arch}")
        self.home()
        here = pathlib.Path(__file__).parent
        if self.kind == "vm":
            # A server for packages can be silent for minutes, and that says nothing about Vas.
            until("QEMU is installed", lambda: sh("timeout 120 apt-get update -q && DEBIAN_FRONTEND=noninteractive timeout 400 apt-get install -yq --no-install-recommends qemu-system-x86 qemu-utils cloud-image-utils socat && echo done"), 1200, 5)
            sh("modprobe vhost_vsock && modprobe vhost_net")
            self.image = fetch(DEBIAN, self.work / "debian.qcow2", DEBIAN_SHA512, "sha512")
            sh(f"ssh-keygen -q -t ed25519 -N '' -f {self.work}/key")
        else:
            sh("modprobe -a wireguard overlay br_netfilter nf_conntrack", check=False)
            sh(["docker", "build", "--quiet", "--build-arg", "PACKAGES=" + " ".join(PACKAGES), "-t", "lab-box", "-f", str(here / "lab.Dockerfile"), str(here)], timeout=900)
            # The kernel counts the watched files of all machines together.
            sh("sysctl -qw fs.inotify.max_user_instances=8192 fs.inotify.max_user_watches=1048576")
        self.machines = [(Vm if self.kind == "vm" else Box)(self, n + 1) for n in range(count)]
        for m in self.machines:
            m.prepare()
            m.start()
        for m in self.machines:
            took = until(f"{m.name} is up", m.is_up, 600, 2)
            say(f"{m.name} is up, waited {took:.0f} s: {m.run('uname -r').strip()}")

    def home(self):
        sh(f"ip link add home0 type bridge && ip link set home0 up && ip addr add {ROUTER}/24 dev home0")
        sh("sysctl -qw net.ipv4.ip_forward=1; sysctl -qw net.bridge.bridge-nf-call-iptables=0", check=False)
        sh("iptables -I FORWARD -i home0 -j ACCEPT && iptables -I FORWARD -o home0 -j ACCEPT && iptables -t nat -I POSTROUTING -s 192.168.77.0/24 ! -d 192.168.77.0/24 -j MASQUERADE")
        sh("ip netns add phone && ip link add phone type veth peer name eth0 netns phone && ip link set phone master home0 up")
        sh(f"ip -n phone addr add {PHONE}/24 dev eth0 && ip -n phone link set eth0 up && ip -n phone link set lo up && ip -n phone route add default via {ROUTER}")
        self.apply_cuts()

    def phone(self, command, check=True, timeout=60):
        """Runs a command on another device of the home network."""
        return sh(["ip", "netns", "exec", "phone", "sh", "-c", command], check=check, timeout=timeout)

    def apply_cuts(self):
        """Each cut is a pair of names: machines, `router` or `phone`."""
        rules = {"forward": [], "input": [], "output": []}
        for a, b in self.cuts:
            for x, y in ((a, b), (b, a)):
                if y == "router":
                    rules["input"].append(f'iifname "{x}" drop')
                elif x == "router":
                    rules["output"].append(f'oifname "{y}" drop')
                else:
                    rules["forward"].append(f'iifname "{x}" oifname "{y}" drop')
        lines = ["table bridge lab", "delete table bridge lab", "table bridge lab {"]
        for hook, found in rules.items():
            lines += [f"chain {hook} {{ type filter hook {hook} priority 0; policy accept;", *found, "}"]
        sh(["nft", "-f", "-"], input="\n".join(lines + ["}"]) + "\n")

    def cut(self, *pairs):
        self.cuts |= {tuple(p) for p in pairs}
        self.apply_cuts()

    def heal(self):
        self.cuts = set()
        self.apply_cuts()

    def each(self, work, machines=None):
        with ThreadPoolExecutor(8) as pool:
            return list(pool.map(work, self.machines if machines is None else machines))

    def put_k3s(self):
        """Puts the files of k3s on every machine, without starting it."""
        suffix = "-arm64" if self.arch == "arm64" else ""
        images = f"k3s-airgap-images-{self.arch}.tar.zst"
        files = [(fetch(f"{K3S}/k3s{suffix}", self.work / "k3s", SHA256[f"k3s{suffix}"]), "/usr/local/bin/k3s"),
                 (fetch(f"{K3S}/{images}", self.work / images, SHA256[images]), f"/var/lib/rancher/k3s/agent/images/{images}"),
                 (fetch(K3S_INSTALL, self.work / "install.sh", SHA256["install.sh"]), "/root/install-k3s.sh")]
        self.each(lambda m: [m.put(f, to) for f, to in files])

    def start_k3s(self, server_config, agent_config=""):
        """The first machine is the control server, the others join it."""
        server = self.machines[0]

        def install(m):
            lines = [f"node-ip: {m.address}", "token: lab"]
            lines += [server_config] if m is server else [f"server: https://{server.address}:6443", agent_config]
            m.write("/etc/rancher/k3s/config.yaml", "\n".join(lines) + "\n", "0600")
            role, unit = ("server", "k3s") if m is server else ("agent", "k3s-agent")
            # An agent says that it has started only when pods have a network, and that comes later.
            m.run(f"INSTALL_K3S_SKIP_DOWNLOAD=true INSTALL_K3S_SKIP_START=true sh /root/install-k3s.sh {role} 2>&1 && systemctl start --no-block {unit}", timeout=300)
        install(server)
        until("the control server answers", lambda: "ok" in server.kubectl("get --raw /readyz"), 180, 2)
        self.each(install, self.machines[1:])
        until("every machine is a node", lambda: len(self.nodes()) == len(self.machines), 180, 2)

    def nodes(self):
        return self.machines[0].get("nodes")["items"]

    def ready_nodes(self):
        return [n["metadata"]["name"] for n in self.nodes() if any(c["type"] == "Ready" and c["status"] == "True" for c in n["status"]["conditions"])]

    def busybox(self):
        """The busybox image that k3s brings, with its tag."""
        for line in self.machines[0].run("k3s ctr images ls -q").splitlines():
            if BUSYBOX in line and "@" not in line:
                return line.strip()
        raise Failed("k3s brings no busybox any more")

    def look(self):
        """Prints what helps to understand a failed test."""
        pods = "k3s kubectl get pods -A -o wide; k3s kubectl get events -A --sort-by=.lastTimestamp | tail -30; for p in $(k3s kubectl get pods -o name | head -8); do echo \"== $p\"; k3s kubectl describe $p | grep -A8 'State:'; k3s kubectl logs --previous --tail=5 $p; done"
        try:
            print(f"--- pods\n{self.machines[0].run(pods, check=False, timeout=60)}", flush=True)
        except Exception as e:
            print(f"--- pods: {e}", flush=True)
        for m in self.machines:
            for command in ["ip addr", "ip route", "nft list tables", "wg show", "tail -n +1 /run/vas/*.json", "systemctl --failed --no-pager", "journalctl --no-pager -n 60 -u vas", "journalctl --no-pager -u 'k3s*' | grep -v 'network not ready' | tail -40"]:
                try:
                    print(f"--- {m.name}: {command}\n{m.run(command, check=False, timeout=20)}", flush=True)
                except Exception as e:
                    print(f"--- {m.name}: {command}: {e}", flush=True)


def main(test, **options):
    """Runs `test(lab)` and shows the state of the machines when it fails."""
    lab = Lab(**options)
    try:
        test(lab)
    except Exception:
        lab.look()
        raise
    say(f"PASS kind={lab.kind} processor={lab.arch}")
