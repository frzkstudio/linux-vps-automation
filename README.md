# Linux VPS Automation

[![CI](https://github.com/frzkstudio/linux-vps-automation/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/frzkstudio/linux-vps-automation/actions/workflows/ci.yml)

**Python · Ubuntu · systemd · journald**

A small disk monitor for a Linux VPS. If usage falls from 93% to 89%, should the critical alert disappear? This worker keeps the alert active until usage falls below 85%, even if the process restarts in between.

I built this standalone demo with AI assistance to illustrate how I manage background services on Ubuntu. It uses synthetic data by default. All processing stays on the machine running the demo.

## Try it in a minute

Run from this directory with Python 3.10 or newer. The standard library is all you need.

```sh
python3 monitor.py
python3 test_monitor.py -v
```

| Simulated disk use | Level | Event | Reason |
| --- | --- | --- | --- |
| 63% | ok | start | First reading |
| 82% | warning | change | Crossed 80% |
| 93% | critical | change | Crossed 90% |
| 89% | critical | sample | Within the recovery margin |
| 74% | ok | change | Below both recovery thresholds |

Use `python3 monitor.py --once` to read the local root filesystem once. This prints the usage percentage, severity and event type. It writes no state. There are no network calls or external notifications.

## How the service works

- [monitor.py](monitor.py) samples the root disk every 60 seconds in service mode. The five percentage point recovery margin prevents repeated alerts near a threshold.
- It records only the last severity in a systemd-managed state directory. A temporary file and atomic replacement keep an interrupted update from overwriting the previous valid level. Missing or invalid state triggers a fresh reading.
- [disk-watch.service](disk-watch.service) uses a dynamic user, a private network namespace and a read-only system filesystem. The worker writes JSON to the journal. Failed processes restart after 10 seconds, with at most four starts per two minutes.
- [Eight tests](test_monitor.py) cover thresholds, recovery, invalid readings, restart behavior, missing or damaged state, failed writes, demo output and the service loop.

## Continuous integration

[CI](.github/workflows/ci.yml) runs on pushes to `main`, pull requests and manual dispatches. It runs the tests on Python 3.10 through 3.15 and checks the systemd unit once on Ubuntu 24.04. The check reads the unit file without installing or starting the service. It does not test the deployed script path or runtime behavior.

To reproduce the checks locally with Python 3.10+ and systemd 250+ on Linux, run the following from the repository root.

```sh
python3 -m unittest discover -v
systemd-analyze verify --man=no --generators=no --recursive-errors=no ./disk-watch.service
```

## Optional Ubuntu lab

For a disposable test VM, first check that the two destination paths are unused. The commands below create a dedicated directory, install the worker and start it for this boot only.

```sh
sudo install -d -m 0755 /opt/disk-watch
sudo install -m 0644 monitor.py /opt/disk-watch/monitor.py
sudo install -m 0644 disk-watch.service /etc/systemd/system/disk-watch.service
sudo systemctl daemon-reload
sudo systemctl start disk-watch.service
sudo journalctl -u disk-watch.service -n 10 --no-pager
sudo systemctl restart disk-watch.service
sudo journalctl -u disk-watch.service -n 10 --no-pager
sudo systemctl stop disk-watch.service
```

With stable disk usage, the first launch logs `start` and the next launch logs `sample` because the worker recovered its previous level. If systemd reports a start limit, inspect the journal and correct the underlying error before restarting.

[GitHub profile](https://github.com/frzkstudio) · [Portofolio dalam Bahasa Indonesia](https://github.com/frzkstudio/portofolio)
