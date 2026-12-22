# SPDX-FileCopyrightText: Copyright (C) 2026 l.khiati
#
# SPDX-License-Identifier: MPL-2.0

"""Run with: python -m unittest discover tests

The App Lab runtime is replaced by a stub: these tests need nothing but Python (psutil too is a stub).
"""

import json
import logging
import os
import pathlib
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def _brick(cls):
    return cls


_brick.loop = lambda f: f
_utils = types.ModuleType("arduino.app_utils")
_utils.brick = _brick
_utils.Logger = logging.getLogger
sys.modules.setdefault("arduino", types.ModuleType("arduino"))
sys.modules["arduino.app_utils"] = _utils

from laulau import system_monitor  # noqa: E402
from laulau.system_monitor import SystemMonitor, numeric_values  # noqa: E402

logging.disable(logging.CRITICAL)
GOLDEN = json.loads((ROOT / "collector/src/golden/uno_q.json").read_text(encoding="utf-8"))


def fake_psutil():
    p = types.ModuleType("psutil")
    p.cpu_percent = lambda interval=None, percpu=False: [10.0, 30.0]
    p.cpu_count = lambda: 2
    p.virtual_memory = lambda: types.SimpleNamespace(total=100, available=60, percent=40.0)
    p.swap_memory = lambda: types.SimpleNamespace(total=0, used=0, percent=0.0)
    p.getloadavg = lambda: (0.5, 0.4, 0.3)
    p.pids = lambda: [1, 2, 3]
    return p


class Monitor(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.file = pathlib.Path(self.dir.name) / "metrics.json"
        self.metrics, self.infos = [], []
        patcher = mock.patch.object(system_monitor, "_POLL_S", 0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def monitor(self, **kwargs):
        m = SystemMonitor(metrics_file=str(self.file), **kwargs)
        m.on_metrics(self.metrics.append)
        m.on_info(self.infos.append)
        m.start()
        return m

    def write(self, n, age=0.0, info=None):
        self.file.write_text(json.dumps({"info": info or {"board": "x"}, "metrics": {"n": n}}), encoding="utf-8")
        stamp = time.time_ns() - int(age * 1e9) + n * 1_000_000
        os.utime(self.file, ns=(stamp, stamp))

    def test_each_sample_is_published_once(self):
        m = self.monitor()
        self.assertIsNone(m.get_metrics())
        self.assertIsNone(m.source)
        self.write(1)
        for _ in range(3):
            m._follow()
        self.write(2)
        m._follow()
        self.assertEqual([s["n"] for s in self.metrics], [1, 2])
        self.assertEqual((m.source, m.error), ("collector", None))
        self.assertEqual(m.get_metrics(), {"n": 2})

    def test_info_is_published_only_when_it_changes(self):
        m = self.monitor()
        for n, info in enumerate([{"v": 1}, {"v": 1}, {"v": 2}], start=1):
            self.write(n, info=info)
            m._follow()
        self.assertEqual(self.infos, [{"v": 1}, {"v": 2}])
        self.assertEqual(m.get_info(), {"v": 2})

    def test_file_of_a_previous_run_is_ignored(self):
        self.write(1, age=3600)
        m = self.monitor()
        m._follow()
        self.assertEqual(self.metrics, [])
        self.write(2)
        m._follow()
        self.assertEqual([s["n"] for s in self.metrics], [2])

    def test_unreadable_files_are_skipped(self):
        m = self.monitor()
        for n, text in enumerate(["", "{", "[]", '{"info": {}}', '{"metrics": 3}']):
            self.file.write_text(text, encoding="utf-8")
            os.utime(self.file, ns=(time.time_ns() + n, time.time_ns() + n * 1_000_000))
            m._follow()
        self.assertEqual(self.metrics, [])

    def test_fallback_then_recovery(self):
        with mock.patch.dict(sys.modules, psutil=fake_psutil()):
            m = self.monitor(stale_after=0.01)
            time.sleep(0.05)
            m._follow()
            m._follow()  # within the same interval: no second sample
        self.assertEqual(len(self.metrics), 1)
        self.assertEqual((m.source, m.error), ("fallback", "collector_silent"))
        self.assertEqual(self.metrics[0]["cpu"]["usage"], 20.0)
        self.assertEqual(numeric_values(self.metrics[0]), {"cpu": 20.0, "mem": 40.0, "load1": 0.5})
        self.write(1)
        m._follow()
        self.assertEqual((m.source, m.error), ("collector", None))

    def test_without_psutil(self):
        with mock.patch.dict(sys.modules, psutil=None):
            m = self.monitor(stale_after=0.01)
            time.sleep(0.05)
            m._follow()
        self.assertEqual((self.metrics, m.error), ([], "no_psutil"))

    def test_a_failing_callback_does_not_stop_the_others(self):
        m = self.monitor()
        seen = []
        m._metrics_callbacks.insert(0, mock.Mock(side_effect=RuntimeError("boom")))
        m.on_metrics(seen.append)
        self.write(1)
        m._follow()
        self.assertEqual(len(seen), 1)

    def test_interval_comes_from_the_brick_variable(self):
        for raw, expected in {"2": 2.0, "0.1": 0.5, "abc": 5.0, "": 5.0}.items():
            with mock.patch.dict(os.environ, SYSMON_INTERVAL=raw):
                self.assertEqual(SystemMonitor().interval, expected)


class NumericValues(unittest.TestCase):
    def test_sample_of_the_collector(self):
        metrics = GOLDEN["second"]
        values = numeric_values(metrics)
        self.assertEqual(values["cpu"], metrics["cpu"]["usage"])
        self.assertEqual(values["temp"], metrics["temps"]["max"])
        self.assertTrue(all(isinstance(v, float) for v in values.values()))

    def test_missing_parts_are_skipped(self):
        self.assertEqual(numeric_values({}), {})
        self.assertEqual(numeric_values({"load": [1, 2, 3], "gpu": {"busy": None}}), {"load1": 1.0})


if __name__ == "__main__":
    unittest.main()
