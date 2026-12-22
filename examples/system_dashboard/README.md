# System Dashboard

A web dashboard of the board, made with the **System Monitor** Brick.

- **Live**: CPU per core, memory, temperatures by area, GPU, NPU, storage, network and the processes that use the most CPU
- **History**: charts over 1 hour, 24 hours and 7 days
- **System & firmware**: board, kernel, operating system, firmware versions and network addresses
- 11 languages: the page follows the language of the browser

## Bricks used

- `laulau:system_monitor`: reads the metrics
- `arduino:dbstorage_tsstore`: keeps the history
- `arduino:web_ui`: serves the page

## How to use it

1. Run the app in Arduino App Lab.
2. Open `http://<board-name>.local:7001` in a browser on the same network.

The history fills up while the app runs. A chart without data means that the board does not provide that measure: see the limits in the README of the Brick.

The page has no password: anyone on your network can open it and see the metrics, the serial number and the addresses of the board.
