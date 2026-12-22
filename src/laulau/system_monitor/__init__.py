# SPDX-FileCopyrightText: Copyright (C) 2026 l.khiati
#
# SPDX-License-Identifier: MPL-2.0

"""Live system metrics of the board: CPU, memory, temperatures, GPU, NPU, network, disks, processes.

The metrics are read by a small collector that runs in its own container (brick_compose.yaml)
and writes them to a file of the app folder. This module follows that file. When the collector
is silent, it falls back on the basic metrics psutil can read from the App container.
"""

from __future__ import annotations

import json
import os
import platform
import threading
import time
from collections.abc import Callable
from typing import Any

from arduino.app_utils import Logger, brick

__all__ = ["SystemMonitor", "numeric_values"]

logger = Logger("SystemMonitor")

_DEFAULT_FILE = "/app/data/sysmon/metrics.json"
_DEFAULT_INTERVAL = 5.0
_MIN_INTERVAL = 0.5
_POLL_S = 0.25


def _disk_rate(metrics: dict, key: str) -> float | None:
    """Total rate of the disks in KiB/s, None when none is known."""
    rates = [d[key] for d in metrics["disk"]["io"] if d[key] is not None]
    return sum(rates) / 1024 if rates else None


# Measures worth plotting or storing over time, extracted from a metrics sample.
_NUMERIC: dict[str, Callable[[dict], float | None]] = {
    "cpu": lambda m: m["cpu"]["usage"],
    "mem": lambda m: m["mem"]["percent"],
    "swap": lambda m: m["mem"]["swap_percent"],
    "temp": lambda m: m["temps"]["max"],
    "gpu": lambda m: m["gpu"]["busy"],
    "npu": lambda m: m["npu"]["busy"],
    "load1": lambda m: m["load"][0],
    "cpu_freq": lambda m: m["cpu"]["freq_avg_mhz"],
    "gpu_freq": lambda m: m["gpu"]["freq_mhz"],
    "net_rx": lambda m: m["net"]["rx_bps"] / 1024,
    "net_tx": lambda m: m["net"]["tx_bps"] / 1024,
    "disk_r": lambda m: _disk_rate(m, "read_bps"),
    "disk_w": lambda m: _disk_rate(m, "write_bps"),
}


def numeric_values(metrics: dict[str, Any]) -> dict[str, float]:
    """Extracts from a metrics sample the values worth storing or plotting over time.

    Args:
        metrics (dict): A sample given by `SystemMonitor`.

    Returns:
        dict[str, float]: The values the board provides, among: cpu, mem, swap, gpu, npu (%),
            temp (°C, the hottest zone), load1, cpu_freq, gpu_freq (MHz), net_rx, net_tx,
            disk_r, disk_w (KiB/s). A value the board does not provide is absent.
    """
    values = {}
    for name, extract in _NUMERIC.items():
        try:
            value = extract(metrics)
        except (KeyError, TypeError, IndexError):
            continue
        if value is not None:
            values[name] = float(value)
    return values


def _interval_from_env() -> float:
    """The period the collector was started with: both read the same Brick variable."""
    raw = os.environ.get("SYSMON_INTERVAL") or _DEFAULT_INTERVAL
    try:
        return max(_MIN_INTERVAL, float(raw))
    except ValueError:
        logger.warning(f"SYSMON_INTERVAL is not a number: {raw!r}")
        return _DEFAULT_INTERVAL


@brick
class SystemMonitor:
    """Streams the system metrics of the board to the app."""

    def __init__(self, metrics_file: str | None = None, stale_after: float | None = None):
        """Creates the monitor. It starts with the app (`App.run()`).

        Args:
            metrics_file (str, optional): File the collector writes. The default matches
                brick_compose.yaml.
            stale_after (float, optional): Seconds without a new sample before falling back on
                psutil. Defaults to three intervals, at least 15 seconds.
        """
        self.interval = _interval_from_env()
        self._file = metrics_file or _DEFAULT_FILE
        self._stale_after = stale_after if stale_after is not None else max(15.0, 3 * self.interval)
        self._lock = threading.Lock()
        self._metrics_callbacks: list[Callable[[dict], None]] = []
        self._info_callbacks: list[Callable[[dict], None]] = []
        self._metrics: dict | None = None
        self._info: dict | None = None
        self._source: str | None = None
        self._seen_mtime: int | None = None
        self._last_sample = 0.0
        self._last_fallback: float | None = None
        self._psutil_missing = False

    def start(self):
        """Called by the App when it starts."""
        self._last_sample = time.monotonic()

    def on_metrics(self, callback: Callable[[dict], None]):
        """Registers a function called with every new sample.

        Args:
            callback (Callable): Receives the metrics as a dict (see docs/API.md). It runs in the
                thread of the Brick: a slow callback delays the next sample.
        """
        self._metrics_callbacks.append(callback)

    def on_info(self, callback: Callable[[dict], None]):
        """Registers a function called when the description of the board is known or changes.

        Args:
            callback (Callable): Receives the description as a dict (see docs/API.md).
        """
        self._info_callbacks.append(callback)

    def get_metrics(self) -> dict | None:
        """Returns the last sample, or None before the first one."""
        with self._lock:
            return self._metrics

    def get_info(self) -> dict | None:
        """Returns the description of the board: model, SoC, kernel, OS, firmware, network."""
        with self._lock:
            return self._info

    @property
    def source(self) -> str | None:
        """Where the last sample comes from: "collector", "fallback" (psutil), or None."""
        with self._lock:
            return self._source

    @property
    def error(self) -> str | None:
        """None when all is well, "collector_silent" in fallback, "no_psutil" without any metrics."""
        with self._lock:
            if self._psutil_missing:
                return "no_psutil"
            return "collector_silent" if self._source == "fallback" else None

    @brick.loop
    def _follow(self):
        """One step of the thread run by the App: publishes a new sample if there is one."""
        snapshot = self._read_new()
        now = time.monotonic()
        if snapshot is not None:
            self._last_sample = now
            self._last_fallback = None
            self._psutil_missing = False
            self._publish(snapshot.get("info"), snapshot["metrics"], "collector")
        elif now - self._last_sample > self._stale_after:
            if self._last_fallback is None or now - self._last_fallback >= self.interval:
                if self._last_fallback is None:
                    logger.warning(f"No metrics from the collector in {self._file}: using psutil")
                self._last_fallback = now
                self._fallback()
        time.sleep(_POLL_S)

    def _read_new(self) -> dict | None:
        """Returns the snapshot of the collector when the file changed since the last call."""
        try:
            stat = os.stat(self._file)
            if stat.st_mtime_ns == self._seen_mtime:
                return None
            first = self._seen_mtime is None
            self._seen_mtime = stat.st_mtime_ns
            # The file left by a previous run of the app is not news.
            if first and time.time() - stat.st_mtime > self._stale_after:
                return None
            with open(self._file, encoding="utf-8") as f:
                snapshot = json.load(f)
        except (OSError, ValueError):
            return None
        return snapshot if isinstance(snapshot, dict) and isinstance(snapshot.get("metrics"), dict) else None

    def _publish(self, info: dict | None, metrics: dict, source: str):
        with self._lock:
            info_changed = info is not None and info != self._info
            if info_changed:
                self._info = info
            self._metrics = metrics
            self._source = source
        if info_changed:
            self._call(self._info_callbacks, info)
        self._call(self._metrics_callbacks, metrics)

    def _call(self, callbacks: list[Callable[[dict], None]], value: dict):
        for callback in list(callbacks):
            try:
                callback(value)
            except Exception as e:
                logger.error(f"{getattr(callback, '__name__', callback)} failed: {e}")

    def _fallback(self):
        """Publishes the basic metrics visible from the App container."""
        try:
            import psutil
        except ImportError:
            with self._lock:
                self._psutil_missing = True
            logger.error("psutil is missing: no metrics")
            return
        with self._lock:
            info = self._info or _basic_info(psutil)
        self._publish(info, _basic_metrics(psutil), "fallback")


def _basic_info(psutil: Any) -> dict:
    u = platform.uname()
    return {
        "board": {"model": None, "hostname": u.node},
        "kernel": {"release": u.release, "version": u.version, "arch": u.machine},
        "cpu": {"count": psutil.cpu_count()},
        "firmware": [],
        "scope": "container",
        "collector": None,
    }


def _basic_metrics(psutil: Any) -> dict:
    """Same shape as the metrics of the collector, with the parts psutil cannot read left empty."""
    cores = psutil.cpu_percent(interval=0.5, percpu=True)
    vm = psutil.virtual_memory()
    sw = psutil.swap_memory()
    return {
        "ts": int(time.time() * 1000),
        "scope": "container",
        "cpu": {
            "usage": round(sum(cores) / len(cores), 1) if cores else None,
            "cores": [{"id": i, "usage": usage} for i, usage in enumerate(cores)],
        },
        "mem": {
            "total": vm.total,
            "used": vm.total - vm.available,
            "available": vm.available,
            "percent": vm.percent,
            "swap_total": sw.total,
            "swap_used": sw.used,
            "swap_percent": sw.percent if sw.total else None,
        },
        "load": list(psutil.getloadavg()),
        "temps": {"zones": [], "max": None},
        "net": {"ifaces": [], "rx_bps": None, "tx_bps": None},
        "wifi": [],
        "disk": {"io": [], "usage": []},
        "gpu": {"present": False},
        "npu": {"present": False},
        "procs": {"count": len(psutil.pids()), "top": []},
        "fallback": True,
    }
