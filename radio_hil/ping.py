"""radio-hil ping: two boards with examples/networking/gnrc/networking ping each other.

The RIOT shells are driven on the Pis by the scripts in radio_hil/pi (breamctrl over the local
serial port); this side only starts them over ssh and reads their JSON."""

import json
import os
import shlex
import subprocess
import sys

from radio_hil.cli import SSH_OPTS, cmd_build_flash, die, entry, parallel, serial_port

PI_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pi")
# Python on the Pis that has breamctrl: its own venv under /opt, like inet-nm and adafruit-nrfutil
PI_PYTHON = os.environ.get("RADIO_HIL_PI_PYTHON", "/opt/breamctrl/bin/python3")


def run_on_pi(name, script, *args):
    """Run radio_hil/pi/<script> on the board's Pi, return the JSON it prints."""
    e = entry(name)
    port, baud = serial_port(e)
    with open(os.path.join(PI_SCRIPTS, script)) as fh:
        code = fh.read()
    remote = f"{PI_PYTHON} - {shlex.join([port, str(baud), *map(str, args)])}"
    res = subprocess.run(["ssh", *SSH_OPTS, e["host"], remote],
                         input=code, text=True, capture_output=True)
    if res.returncode:
        die(f"{name}: {script} failed on {e['host']}:\n{res.stderr.strip()}")
    return json.loads(res.stdout)


def cmd_ping(names, app, size, count, interval):
    cmd_build_flash(names, app)
    ifs = parallel(lambda name: run_on_pi(name, "ifconfig.py"), names)
    # an interface of each board on the same channel
    pair = next(((a, b) for a, ia in ifs[0].items() for b, ib in ifs[1].items()
                 if ia["channel"] == ib["channel"]), None)
    if not pair:
        die(f"no common channel: {names[0]} {ifs[0]}, {names[1]} {ifs[1]}")
    ok = True
    for src, dst in ((0, 1), (1, 0)):
        addr = ifs[dst][pair[dst]]["link_local"]
        print(f"==> {names[src]} pings {addr}")
        res = run_on_pi(names[src], "ping.py", addr, pair[src], size, count, interval)
        print("\n".join(res["summary"]) or "no ping statistics")
        ok &= res["received"] > 0
    if not ok:
        sys.exit(1)
