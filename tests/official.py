"""Runs the official tests of Kubernetes for the network on three machines with Vas.

These are all tests of the group sig-network that every cluster must pass. The rules between pods are not
among them, and Vas does not enforce those. It runs only on a machine of GitHub.
"""
import os
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
from cluster import start  # noqa: E402
from lab import Failed, fetch, main, say, sh  # noqa: E402

PROGRAM = sys.argv[1]
RELEASE = "https://dl.k8s.io/v1.37.4"
SHA256 = {
    "amd64": "584417c7ac9fe3f8a798b330cc3dbe084fcd5f8d6ec0564f4fbe78dd025903d4",
    "arm64": "e29dc56ab49595050ac8e07e1a2bed973b682d898caf69a6e0e1427891df7bde",
}


def test(lab):
    name = f"kubernetes-test-linux-{lab.arch}.tar.gz"
    archive = fetch(f"{RELEASE}/{name}", lab.work / name, SHA256[lab.arch])
    sh(["tar", "-xzf", str(archive), "-C", str(lab.work), "kubernetes/test/bin/e2e.test", "kubernetes/test/bin/ginkgo"])
    start(lab, PROGRAM)
    server = lab.machines[0]
    access = lab.work / "access"
    access.write_text(server.run("cat /etc/rancher/k3s/k3s.yaml").replace("127.0.0.1", server.address))
    access.chmod(0o600)
    folder = lab.work / "kubernetes/test/bin"
    command = [f"{folder}/ginkgo", "--procs=4", "--timeout=100m", "--no-color", r"--focus=\[sig-network\].*\[Conformance\]", "--skip=NetworkPolicy", f"{folder}/e2e.test", "--",
               f"--kubeconfig={access}", "--provider=skeleton", "--allowed-not-ready-nodes=0"]
    out = lab.work / "official.txt"
    with open(out, "w") as f:
        status = subprocess.run(command, stdout=f, stderr=subprocess.STDOUT, timeout=6600, env={**os.environ, "KUBECONFIG": str(access)}).returncode
    text = out.read_text()
    counts = re.search(r"(\d+) Passed \| (\d+) Failed", text)
    failed = sorted(set(re.findall(r"^\s*\[FAIL\] (.*)$", text, re.M)))
    if status or not counts or int(counts[1]) < 30 or int(counts[2]):
        print(text[-12000:], flush=True)
        raise Failed(f"status {status}, {counts and counts[0]}\n" + "\n".join(failed))
    say(f"PASS the official tests of Kubernetes 1.37.4 for the network: {counts[0]}")


main(test, count=3, memory=4096)
