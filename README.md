# System Monitor Brick

Live system metrics of the Arduino UNO Q and VENTUNO Q for [Arduino App Lab](https://docs.arduino.cc/software/app-lab/): per-core CPU, memory, temperatures, GPU, NPU, network, disks, processes, kernel and firmware versions.

![Live view of the example dashboard: CPU, memory, temperatures, GPU, NPU, storage, network and processes](docs/images/live.png)

- [What it does and how to use it](src/laulau/system_monitor/README.md)
- [API reference](docs/API.md)
- [Example: a web dashboard with 7 days of history](examples/system_dashboard/)

## Screenshots

The **System Dashboard** example, with measurements of a VENTUNO Q. The serial number is masked; the host name and addresses are sample values.

**History** over 1 hour, 24 hours or 7 days:

![CPU, memory, temperature, load, frequency, network and disk charts over 7 days](docs/images/history.png)

**System and firmware**:

![Board, kernel, firmware, operating system and network details](docs/images/system.png)

## Next to another app

App Lab runs one app at a time, and an app that uses this Brick counts as one. To watch the board while your own app works, add the Brick to that app:

```python
from arduino.app_utils import App
from laulau.system_monitor import SystemMonitor

monitor = SystemMonitor()
monitor.on_metrics(lambda m: print(m["cpu"]["usage"], m["mem"]["percent"], m["temps"]["max"]))

# ... the rest of your app ...

App.run()
```

## Repository

| Folder | |
| --- | --- |
| `src/laulau/system_monitor/` | The Brick: Python class, configuration, container definition |
| `collector/` | The collector, in Rust |
| `container/` | Dockerfile of the collector image, published as `ghcr.io/laulau/sysmon-collector` |
| `examples/` | Apps that use the Brick |
| `tests/` | Tests of the Python class |

## Tests

```sh
python -m unittest discover tests
cd collector && cargo test
```

## Publish a version

1. Change `version` in `src/laulau/system_monitor/brick_config.yaml`, and the version in `examples/system_dashboard/app.yaml`. Push.
2. Run the **Build collector image** workflow. Its summary gives the `image:` line, with its digest.
3. The first time only: make the `sysmon-collector` package public (GitHub profile > Packages > Package settings).
4. Put that line in `src/laulau/system_monitor/brick_compose.yaml`. Push.
5. Publish a GitHub release whose tag is the version (`1.0.0`, without `v`). Its notes receive the link to submit it to the [Arduino Brick Registry](https://github.com/arduino/arduino-brick-registry).

## License

[MPL-2.0](LICENSE). The dashboard example derives from the *System Resources Logger* example of [arduino/app-bricks-examples](https://github.com/arduino/app-bricks-examples) (MPL-2.0). It includes [Chart.js](https://www.chartjs.org) and the [Socket.IO](https://socket.io) client (MIT), and the Open Sans and Roboto Mono fonts (OFL-1.1). See the [third-party notices](examples/system_dashboard/THIRD-PARTY-NOTICES.md).

This project is not made, endorsed or supported by Arduino.
