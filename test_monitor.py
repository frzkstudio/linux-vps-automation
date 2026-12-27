import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import monitor


class DiskWatchTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual([monitor.level(x) for x in [0, 79.9, 80, 90, 100]],
                         ["ok", "ok", "warning", "critical", "critical"])

    def test_recovery_margin(self):
        self.assertEqual(monitor.level(85, "critical"), "critical")
        self.assertEqual(monitor.level(84.9, "critical"), "warning")
        self.assertEqual(monitor.level(75, "warning"), "warning")
        self.assertEqual(monitor.level(74.9, "warning"), "ok")

    def test_invalid_sample(self):
        for value in [-1, 101, float("nan")]:
            with self.assertRaises(ValueError):
                monitor.level(value)

    def test_restart_preserves_alarm(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "level"
            monitor.measure(93, None, path)
            current = monitor.measure(89, monitor.read_state(path), path)
            self.assertEqual(current["level"], "critical")
            self.assertEqual(current["event"], "sample")
            monitor.measure(70, monitor.read_state(path), path)
            self.assertEqual(monitor.read_state(path), "ok")

    def test_missing_or_bad_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "level"
            self.assertIsNone(monitor.read_state(path))
            path.write_bytes(b"corrupt")
            self.assertIsNone(monitor.read_state(path))

    def test_failed_replace_keeps_old_state(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "level"
            monitor.checkpoint(path, "warning")
            with patch("monitor.os.replace", side_effect=PermissionError):
                with self.assertRaises(PermissionError):
                    monitor.checkpoint(path, "ok")
            self.assertEqual(monitor.read_state(path), "warning")
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_demo_output(self):
        output = subprocess.check_output([sys.executable, monitor.__file__], text=True)
        rows = [json.loads(line) for line in output.splitlines()]
        self.assertEqual([r["level"] for r in rows],
                         ["ok", "warning", "critical", "critical", "ok"])
        self.assertEqual([r["event"] for r in rows],
                         ["start", "change", "change", "sample", "change"])

    def test_service_mode(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict("os.environ", STATE_DIRECTORY=folder), \
                    patch.object(sys, "argv", ["monitor.py", "--service"]), \
                    patch("monitor.disk_percent", return_value=92), \
                    patch("monitor.time.sleep", side_effect=KeyboardInterrupt), \
                    patch("builtins.print") as out:
                with self.assertRaises(KeyboardInterrupt):
                    monitor.main()
                self.assertEqual(json.loads(out.call_args.args[0])["level"], "critical")
                self.assertEqual(monitor.read_state(Path(folder) / "level"), "critical")


if __name__ == "__main__":
    unittest.main()
