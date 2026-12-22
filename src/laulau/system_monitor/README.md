# System Monitor

Live system metrics of the board, for your app: per-core CPU, memory, every temperature zone, GPU, NPU, network, disks, processes, kernel and firmware versions.

## Overview

The Brick has two parts:

- a **collector**, written in Rust, that runs in its own container next to your app. It reads `/proc` and `/sys` at a regular interval and writes the result to a file of the app folder. On a VENTUNO Q it uses about 2 MB of memory;
- a **Python class**, `SystemMonitor`, that gives each new sample to your app.

The metrics are those of the whole board, not only of the app: every process, the network interfaces, the board OS. Nothing has to be installed on the board, and nothing leaves it.

## Features

- CPU: global and per-core usage and frequency, iowait, load average
- Memory: used, available, cache, shared, swap, zram
- Temperatures: every thermal zone, and the hottest one
- GPU and NPU: presence, frequency, state, usage and processes using them (see [limits](#limits))
- Network: throughput per interface, state, Wi-Fi signal, IP and MAC addresses
- Disks: throughput per disk, usage of the main filesystem
- Processes: count, threads, and those that use the most CPU
- Description of the board: model, SoC, kernel, OS, firmware of the coprocessors and of the storage
- Basic metrics with `psutil` when the collector does not run

## Prerequisites

- Arduino UNO Q or VENTUNO Q
- Arduino App Lab 0.13 or later (Arduino App CLI 0.15)
- An internet connection the first time, to download the image of the collector

## Code example and usage

```python
from arduino.app_utils import App
from laulau.system_monitor import SystemMonitor

monitor = SystemMonitor()


def show(metrics: dict):
    print(f"CPU {metrics['cpu']['usage']} %, hottest zone {metrics['temps']['max']} °C")


monitor.on_metrics(show)

App.run()
```

`numeric_values` picks the values worth storing or plotting. With the *Database - Time Series* Brick:

```python
from arduino.app_bricks.dbstorage_tsstore import TimeSeriesStore
from laulau.system_monitor import SystemMonitor, numeric_values

db = TimeSeriesStore()
monitor = SystemMonitor()


def store(metrics: dict):
    for measure, value in numeric_values(metrics).items():
        db.write_sample(measure, value, metrics["ts"])


monitor.on_metrics(store)
```

The **System Dashboard** example is a complete web dashboard, live and with 7 days of history, in 11 languages.

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `SYSMON_INTERVAL` | `5` | Seconds between two samples, from 0.5 to 86400 |
| `SYSMON_TOP` | `8` | Number of processes listed |

## Methods

| | |
| --- | --- |
| `on_metrics(callback)` | Calls `callback(metrics)` with every new sample |
| `on_info(callback)` | Calls `callback(info)` when the description of the board is known or changes |
| `get_metrics()` | Last sample, or `None` |
| `get_info()` | Description of the board, or `None` |
| `source` | `"collector"`, `"fallback"` or `None` |
| `error` | `None`, `"collector_silent"` or `"no_psutil"` |
| `interval` | Seconds between two samples |
| `numeric_values(metrics)` | Function: the values of a sample worth storing, as a flat dict |

The content of `metrics` and `info` is described in the API reference (`docs/API.md`).

## Limits

A value the board does not provide is `None`: the available sources depend on the board and on its kernel.

- **GPU usage** comes from the processes that use the GPU. The collector is not root: it sees those of the app user, which include the apps of App Lab, but not those of the system, such as a desktop session run by root. Without any visible process, `gpu["busy"]` is `None`.
- **Disks**: only the filesystem that holds the app is measured, not external drives.

## Permissions of the collector

To see the board and not only its container, the collector shares the process and network namespaces of the board (`pid: host`, `network_mode: host`), and runs without the default AppArmor profile, which hides the processes that use the GPU and the NPU.

In return it has nothing else: no root, no Linux capability, no device, no open port, a read-only filesystem. It can only write to `data/sysmon/` in the app folder. Its image contains a single program, built from the `collector/` folder of the repository.

The description of the board includes its serial number and its IP and MAC addresses. They stay in your app: think about it before sending `info` elsewhere.

## Errors

- **`collector_silent`**: no sample for three intervals (15 seconds at least). The Brick gives basic metrics from `psutil`, limited to the container of the app, until the collector is back. Look at the log of the `sysmon-collector` container. A `SYSMON_INTERVAL` out of range stops it.
- **`no_psutil`**: the collector is silent and `psutil` is not installed either. There are no metrics.
- An exception raised by a callback is logged, and the next callbacks still run.

## License

[MPL-2.0](https://www.mozilla.org/MPL/2.0/)
