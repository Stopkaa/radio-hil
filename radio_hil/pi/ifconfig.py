"""Runs on the Pi: the radio interfaces of a RIOT node (gnrc networking) as JSON.

python3 ifconfig.py PORT BAUD
-> {"6": {"channel": 26, "link_local": "fe80::..."}}"""

import asyncio
import json
import re
import sys

from breamctrl import CommandTimeout, Node, SerialTransport

IFACE = re.compile(r"^Iface\s+(\d+)\s.*Channel:\s*(\d+)")
LINK_LOCAL = re.compile(r"inet6 addr:\s*(fe80::\S+)\s+scope:\s*link")


async def open_shell(port, baud):
    """Node with an answering RIOT shell; input right after opening can get lost."""
    node = Node(SerialTransport(port, baud))
    await node.start()
    for _ in range(20):
        try:
            await node.call("", timeout=1)
            return node
        except CommandTimeout:
            pass
    await node.stop()
    sys.exit(f"{port}: the RIOT shell does not answer")


async def main(port, baud):
    node = await open_shell(port, baud)
    try:
        lines = (await node.call("ifconfig")).lines
    finally:
        await node.stop()
    found, iface = {}, None
    for line in lines:
        if m := IFACE.search(line):
            iface = m.group(1), int(m.group(2))
        elif (m := LINK_LOCAL.search(line)) and iface:
            found[iface[0]] = {"channel": iface[1], "link_local": m.group(1)}
    print(json.dumps(found))


asyncio.run(main(sys.argv[1], int(sys.argv[2])))
