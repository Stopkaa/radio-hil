# Interop test

Checks that the IEEE 802.15.4 radios in the HIL work with each other. The
pairs are tested one after another: only the two boards of a pair are on,
they keep the settings of the example (channel, PHY, ...) and ping each other
in both directions, like
[Release-Spec 04](https://github.com/RIOT-OS/Release-Specs/blob/master/04-single-hop-6lowpan-icmp/test_spec04.py).
Which pings run is set in `radios.yaml` (see [Ping runs](#ping-runs)), by
default (100 pings for now, Release-Spec 04 uses 10000):

| Ping run | Shell command | Duration |
|---|---|---|
| `short` (unfragmented) | `ping <addr> -s 10 -c 100 -i 30` | ~3 s |
| `long` (fragmented) | `ping <addr> -s 1024 -c 100 -i 300` | ~30 s |

`long` only runs if `short` passed in that direction. A ping run passes if
the packet loss is below 10 % and the packet buffer (`pktbuf`) of both boards
is empty 10 s after the ping. If a shell does not answer anymore, it is a
`hang`. All results of a test are collected in one file, `summary.md`.

The script runs on your laptop. It builds and powers the boards with
`radio-hil` and talks to the RIOT shells with `riotctrl` over
`radio-hil serial`.

## Setup

1. `radio-hil` installed and working (`radio-hil fetch` shows the boards).
2. `python3` on all Pis (used by `radio-hil serial`).
3. In the same Python environment as `radio-hil`:

   ```sh
   pip install -r tests/interop/requirements.txt
   ```

   `riotctrl_shell` is not installed, the script takes it from
   `<riotbase>/dist/pythonlibs`.
4. A RIOT checkout and its toolchains for all boards in `radios.yaml`.

## Run

From your RIOT checkout (or give it with `--riotbase`):

```sh
cd ~/RIOT
python ~/radio-hil/tests/interop/interop_test.py --dry-run           # only show the plan
python ~/radio-hil/tests/interop/interop_test.py --radios nrf52840dk samr21-xpro
python ~/radio-hil/tests/interop/interop_test.py --pings short      # only the short ping
python ~/radio-hil/tests/interop/interop_test.py --dut nrf52840dk    # only pairs with the nrf52840dk
python ~/radio-hil/tests/interop/interop_test.py                     # everyone against everyone
```

With 10000 pings a full run takes many hours, so start it in `tmux` (or with
`nohup`) and keep the laptop from going to sleep.

| Option | |
|---|---|
| `--riotbase DIR` | RIOT checkout to build from (default: current folder) |
| `--dut RADIO` | only the pairs with this radio |
| `--radios R1 R2 ...` | only these radios |
| `--pings NAME ...` | only these ping runs from `radios.yaml`, e.g. `--pings short` |
| `--count N` | pings per ping run (instead of `count`), for a quick check |
| `--results DIR` | where the result folders go (default: `interop-results`) |
| `--resume DIR` | continue an aborted test, see below |
| `--skip-build` | use the firmware of an earlier build of the same RIOT commit |
| `--skip-flash` | the boards already have the firmware of their first radio |
| `--all-on` | all boards stay on with their shells open, see [All boards on](#all-boards-on) |
| `--radios-file FILE` | another radio file (default: `radios.yaml` next to the script) |

## What happens

1. **Build** `examples/networking/gnrc/networking` for every radio, with
   `USEMODULE=shell_cmd_gnrc_pktbuf` and the radio's `make` variables. Every
   radio gets its own folder: `<riotbase>/build/interop/<commit>/<radio>/`.
   So a run on another RIOT version (e.g. `--riotbase ~/RIOT-master`) does not
   touch these builds.
2. **Pairs, one after another**: two radios are a pair if they have a band in
   common (2.4 GHz or sub-GHz). For each pair:
   1. all boards off, the two boards of the pair on (never more than two, so
      the USB of the Pis does not run out of bandwidth);
   2. a board that does not have the radio's firmware yet is flashed (once
      per test; the OpenMote-B is reflashed when the other variant is
      needed);
   3. both shells are opened, the 802.15.4 interface of the band is taken as
      the example set it up (default channel 26 on 2.4 GHz, 5 on sub-GHz).
      Nothing is changed; if the two boards are on different channels, that
      is an `error`;
   4. A pings B, then B pings A (`short`, then `long`, `pktbuf` after each);
   5. both boards off.

   A radio with two exemplars is also tested against itself, in one direction
   only (both ends are the same radio). If a shell hangs in the first
   direction, both boards are switched off and on again for the second.

### All boards on

With `--all-on` the boards are not switched on and off for every pair. At
the start all boards of the test are switched on (boards that are already on,
e.g. after a USB controller restart, stay as they are), each is flashed when
it is first needed and its shell stays open. For each pair only those two
boards ping each other, all others are on but idle.

This is faster and closer to a real network: a board that gets into a bad
state (full pktbuf, crashed radio) stays in it for its next pairs, which then
show up in the results. Only a board whose shell does not answer anymore is
power cycled. The OpenMote-B pairs are ordered so that it is reflashed only
once per variant. At the end (and after `Ctrl+C`) the boards stay on.

## Results

Every test gets a folder `interop-results/<date>-<time>-<commit>/`:

| File | |
|---|---|
| `summary.md` | **all results**: one row per direction and ping run with sender, receiver, band, channel, result, loss, RTT, pktbuf; written after every pair |
| `results.jsonl` | the same with all values, one JSON line each (used by `--resume`) |
| `plan.json` | commit, options, boards and the planned pairs |
| `flashed.json` | which radio firmware is on which board |
| `logs/build-<radio>.log` | build output |
| `logs/<n>-<board A>-<board B>-<board>.log` | full shell output of both boards of pair n |
| `logs/<n>-<board A>-<board B>-flash.log` | flash output of pair n |

Results: `passed`, `failed` (loss >= 10 % or pktbuf not empty), `hang`
(a shell did not answer), `error` (e.g. no 802.15.4 interface found),
`skipped` (the ping run before did not pass). The script exits with 0 only if
everything passed.

**Resume:** results are saved after every ping run. After `Ctrl+C` (the boards
are switched off) or a crash, run the same command again with
`--resume <result folder>`; finished directions are skipped. With `--skip-build`
it starts right away.

## Ping runs

The `test` section of `radios.yaml` has a list `pings`: one entry per ping
run, done one after another in each direction. Add, remove or change entries
as you like:

```yaml
test:
  pings:
    - name: short        # name in the report and for --pings
      size: 10           # ping -s, payload in bytes
      count: 100         # ping -c
      interval: 30       # ping -i, ms between pings
    - name: long
      size: 1024
      count: 100
      interval: 300
      max_loss: 5        # optional, only for this ping run
  ping_timeout: 1000     # ms, ping -W (per ping run: timeout)
  max_loss: 10           # percent, a ping run passes below this
  pktbuf_wait: 10        # s after a ping before pktbuf is checked
  stop_on_fail: true     # next ping run only if this one passed
```

`--pings short` runs only some of them (always in the order of the file),
`--count 100` changes `count` of all of them.

## Adding a radio

Not in the test: `nucleo-wl55jc` (its radio is LoRa, not 802.15.4) and
`openlabs-kw41z-mini` (needs a SWD debug probe on the Pi first).

Add it to `radios.yaml`, the pairs follow from its properties:

```yaml
radios:
  my-radio:
    board: nucleo-f767zi           # RIOT board, as in 'radio-hil list'
    band: 2.4ghz                   # 2.4ghz or subghz (or [2.4ghz, subghz])
    make: {USEMODULE: at86rf233}   # optional build variables
```

`make` variables are passed as environment variables, so they add to what
the board sets (`USEMODULE`, `CFLAGS`, `DISABLE_MODULE`, ...). Pairs that
should not run go into `exclude`, e.g. `exclude: [[frdm-kw41z, mrf24j40]]`.
The ping parameters are in the `test` section, see [Ping runs](#ping-runs).
