"""Runs on the Pi: a RIOT node (gnrc networking) pings an address, the statistics as JSON.

python3 ping.py PORT BAUD ADDR IFACE SIZE COUNT INTERVAL_MS
-> {"transmitted": 10, "received": 10, "summary": ["10 packets transmitted, ...", ...]}"""

import asyncio
import json
import re
import sys

from breamctrl import CommandTimeout, Node, SerialTransport

STATS = re.compile(r"(\d+) packets transmitted, (\d+) packets received")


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


async def main(port, baud, addr, iface, size, count, interval):
    node = await open_shell(port, baud)
    timeout = count * (interval + 1000) / 1000 + 10      # every ping times out at worst
    try:
        res = await node.call(f"ping {addr}%{iface} -s {size} -c {count} -i {interval}",
                              timeout=timeout)
    finally:
        await node.stop()
    summary = [line for line in res.lines if "packet" in line or "round-trip" in line]
    m = next(filter(None, map(STATS.search, summary)), None)
    print(json.dumps({"transmitted": int(m.group(1)) if m else 0,
                      "received": int(m.group(2)) if m else 0,
                      "summary": summary}))


a = sys.argv
asyncio.run(main(a[1], int(a[2]), a[3], a[4], int(a[5]), int(a[6]), int(a[7])))
