"""Asks the home network twice a second who has some addresses, and writes down every answer.

It runs in the network of the phone: watch.py DEVICE OWN_ADDRESS FILE ADDRESS...
"""
import json
import pathlib
import socket
import struct
import sys
import time

device, own, file, wanted = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
mac = bytes.fromhex(pathlib.Path(f"/sys/class/net/{device}/address").read_text().strip().replace(":", ""))
s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0806))
s.bind((device, 0x0806))
with open(file, "a", buffering=1) as out:
    while True:
        start = time.time()
        for address in wanted:
            s.send(b"\xff" * 6 + mac + struct.pack("!HHHBBH", 0x0806, 1, 0x0800, 6, 4, 1) + mac + socket.inet_aton(own) + bytes(6) + socket.inet_aton(address))
        found = {a: [] for a in wanted}
        while (left := start + 0.5 - time.time()) > 0:
            s.settimeout(left)
            try:
                p = s.recv(100)
            except TimeoutError:
                break
            # An answer to this device. Announcements are requests or go to everyone.
            sender = socket.inet_ntoa(p[28:32])
            if struct.unpack("!H", p[20:22])[0] == 2 and p[:6] == mac and sender in found:
                who = p[22:28].hex(":")
                if who not in found[sender]:
                    found[sender].append(who)
        out.write(json.dumps({"time": start, "found": found}) + "\n")
