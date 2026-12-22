# SPDX-FileCopyrightText: Copyright (C) 2026 l.khiati
#
# SPDX-License-Identifier: MPL-2.0

"""Dashboard of the board: the System Monitor Brick gives the metrics, the time series database
keeps their history, and the web page shows both. Open http://<board>:7001
"""

from arduino.app_bricks.dbstorage_tsstore import TimeSeriesStore
from arduino.app_bricks.web_ui import WebUI
from arduino.app_utils import App
from laulau.system_monitor import SystemMonitor, numeric_values

WINDOWS = {"1m", "5m", "10m", "15m", "30m", "1h", "3h", "6h", "12h", "1d"}

db = TimeSeriesStore()
ui = WebUI(port=7001)
monitor = SystemMonitor()


def status() -> dict:
    return {"source": monitor.source, "error": {"code": monitor.error} if monitor.error else None}


def info_message() -> dict:
    return {"info": monitor.get_info(), "interval": monitor.interval, **status()}


def on_metrics(metrics: dict):
    ui.send_message("metrics", {**metrics, **status()})
    for measure, value in numeric_values(metrics).items():
        db.write_sample(measure, value, metrics["ts"])


def on_info(info: dict):
    ui.send_message("info", info_message())


def on_connect(sid: str):
    ui.send_message("info", info_message(), room=sid)
    metrics = monitor.get_metrics()
    if metrics:
        ui.send_message("metrics", {**metrics, **status()}, room=sid)


def get_samples(measure: str, start: str, window: str):
    if window not in WINDOWS:
        return {"error": f"unknown aggregation window: {window}"}
    samples = db.read_samples(measure=measure, start_from=start, aggr_window=window, aggr_func="mean", limit=500)
    return [{"ts": s[1], "value": s[2]} for s in samples if s[2] is not None]


monitor.on_metrics(on_metrics)
monitor.on_info(on_info)
ui.on_connect(on_connect)
ui.expose_api("GET", "/info", info_message)
ui.expose_api("GET", "/get_samples/{measure}/{start}/{window}", get_samples)

App.run()
