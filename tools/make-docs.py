#!/usr/bin/env python3
"""Writes docs/tools.md from what the program itself says about its tools. From Nekyia, commit 3031ece.

Use: python3 tools/make-docs.py PROGRAM [--check]

With --check, it changes nothing and fails when the file is not up to date.
"""
import json
import pathlib
import subprocess
import sys

FILE = pathlib.Path(__file__).parent.parent / "docs" / "tools.md"
OWNER = {
    "install": "Makes Vas a service of this machine, and changes no network. `install.sh` runs this",
    "range": "Says which addresses of the home network Vas may use. Shows a preview first",
    "on": "Takes over the network from Flannel and ServiceLB. First on the machine with the control server, then on the others with the file that the first one wrote. Shows a preview first",
    "off": "Gives the network back to k3s. Shows a preview first",
    "accept": "Accepts a new machine, or a machine with a new key. Shows the key first",
    "resume": "Ends the emergency stop",
    "limit": "Sets how many changes agents can make in an hour",
    "connect": "Makes an account in the k3s of this machine and uses it, or uses the access in this file, in the form of `kubectl` and with a token",
    "upgrade": "Changes to the version in a signed release file, and back by itself when that one is not healthy. Shows a preview first",
    "rollback": "Goes back to the version before. Shows a preview first",
    "backup": "Saves the decisions of the owner and the log of changes in a new folder there. Without keys and tokens",
    "restore": "Puts the decisions of a backup back. Shows a preview first",
    "uninstall": "Gives the network back to k3s and removes everything that Vas made. Shows a preview first",
}


def usage(program, name):
    """The program says how a command is used when it is used wrongly."""
    done = subprocess.run([program, name, "--no-such-option"], capture_output=True, text=True)
    text = json.loads(done.stdout)["cause"]
    assert text.startswith("Use: "), text
    return text[5:].split(" [--json")[0]


def tools(program):
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "docs", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    done = subprocess.run([program, "mcp"], input="".join(json.dumps(m) + "\n" for m in messages), capture_output=True, text=True, timeout=30)
    return next(m["result"]["tools"] for m in map(json.loads, done.stdout.splitlines()) if m.get("id") == 2)


def text(program):
    lines = ["# Tools", "", "Made by `tools/make-docs.py` from the program. Do not change it by hand.", "",
             "Agents use the seven tools over MCP, with `vas mcp`, or as commands. With `--json`, a command answers with the same JSON as the tool. What each error code means is in [errors.md](errors.md).", "",
             "Changes happen in two steps: the first call shows what will happen and gives a value `confirm`. The same call with that value makes the change. Only `pause` works at once.", "", "## For agents", ""]
    for tool in tools(program):
        lines += [f"### `{tool['name']}`", "", tool["description"], "", "```text", usage(program, tool["name"]), "```", ""]
        fields = tool["inputSchema"].get("properties", {})
        if fields:
            lines += ["| Argument over MCP | Meaning |", "|---|---|"]
            needed = tool["inputSchema"].get("required", [])
            lines += [f"| `{name}`{' (needed)' if name in needed else ''} | {field.get('description', '')} |" for name, field in fields.items()] + [""]
    lines += ["## For the owner", "", "Only the administrator can use these. They are not in the list over MCP.", "", "| Command | What it does |", "|---|---|"]
    lines += [f"| `{usage(program, name)}` | {what} |" for name, what in OWNER.items()]
    return "\n".join(lines) + "\n"


new = text(sys.argv[1])
if "--check" in sys.argv:
    if not FILE.exists() or FILE.read_text() != new:
        sys.exit("docs/tools.md is not up to date. Run: python3 tools/make-docs.py target/vas")
    print("ok: docs/tools.md is up to date")
else:
    FILE.write_text(new)
