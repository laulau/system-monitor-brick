# System Monitor API

```python
from laulau.system_monitor import SystemMonitor, numeric_values
```

## `SystemMonitor(metrics_file=None, stale_after=None)`

Follows the metrics of the collector. Create it before `App.run()`, which starts it.

- `metrics_file` (`str`): file written by the collector. Keep the default unless you change `brick_compose.yaml`.
- `stale_after` (`float`): seconds without a new sample before falling back on `psutil`. Default: three intervals, at least 15 seconds.

### `on_metrics(callback)`

Calls `callback(metrics: dict)` with every new sample, in the thread of the Brick. A slow callback delays the next sample.

### `on_info(callback)`

Calls `callback(info: dict)` when the description of the board is known, then each time it changes.

### `get_metrics() -> dict | None`, `get_info() -> dict | None`

The last sample and the description of the board. `None` before the first sample.

### `source`, `error`, `interval`

- `source`: `"collector"`, `"fallback"` (psutil) or `None` before the first sample.
- `error`: `None`, `"collector_silent"` or `"no_psutil"`.
- `interval`: seconds between two samples, from `SYSMON_INTERVAL`.

## `numeric_values(metrics) -> dict[str, float]`

The values of a sample worth storing or plotting. A value the board does not provide is absent.

| Key | Unit | |
| --- | --- | --- |
| `cpu`, `mem`, `swap`, `gpu`, `npu` | % | Usage |
| `temp` | °C | Hottest zone |
| `load1` | | Load average over 1 minute |
| `cpu_freq`, `gpu_freq` | MHz | Average over the cores, GPU |
| `net_rx`, `net_tx`, `disk_r`, `disk_w` | KiB/s | Total throughput |

## `metrics`

Sizes are in bytes, rates in bytes per second, frequencies in MHz, percentages from 0 to 100. Any value can be `None`.

| Key | Content |
| --- | --- |
| `ts` | Time of the sample, in milliseconds since 1970 |
| `scope` | `"host"`: the whole board. `"container"`: the container of the app (fallback) |
| `uptime_s` | Seconds since the board started |
| `cpu` | `usage`, `iowait`, `count`, `freq_avg_mhz`, `freq_max_mhz`, `cores`: list of `{id, usage, mhz, max_mhz}` |
| `load` | Load average over 1, 5 and 15 minutes |
| `mem` | `total`, `used`, `available`, `free`, `cached`, `buffers`, `shared`, `percent`, `swap_total`, `swap_used`, `swap_percent`, `zram` |
| `temps` | `max` and `zones`: list of `{name, c}`, in °C |
| `net` | `rx_bps`, `tx_bps`, `ifaces`: list of `{iface, state, rx_bps, tx_bps, rx_total, tx_total}` |
| `wifi` | List of `{iface, quality, signal_dbm}` |
| `disk` | `io`: list of `{dev, read_bps, write_bps, read_total, write_total}`; `usage`: list of `{mount, source, fstype, total, used, available, percent}` |
| `gpu`, `npu` | `present`, `name`, `busy` (%), `busy_source`, `freq_mhz`, `freq_max_mhz`, `state`, `users`: list of `{pid, name, kind}` |
| `procs` | `count`, `threads`, `top`: list of `{pid, name, cpu, rss}` |

In fallback, `fallback` is `True`, and only `cpu`, `mem`, `load` and `procs["count"]` are filled in.

## `info`

| Key | Content |
| --- | --- |
| `board` | `model`, `family` (`"UNO Q"` or `"VENTUNO Q"`), `hostname`, `serial`, `compatible`, `soc`, `soc_family`, `soc_id`, `soc_revision`, `soc_vendor` |
| `cpu` | `count`, `max_mhz`, `governor`, `types`: list of `{name, count}` |
| `kernel` | `release`, `version`, `arch`, `compiler`, `preempt`, `modules`, `tainted`, `cmdline`, `boot_params` |
| `os` | `name`, `id`, `version`, `build` |
| `firmware` | List of `{kind, name, version, state, driver, detail, source}` |
| `network` | `addresses`: `{interface: [ip, ...]}`, `mac`: `{interface: mac}` |
| `scope`, `collector` | As in `metrics`; version of the collector |
