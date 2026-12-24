from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "skills" / "mac-doctor" / "scripts"))
import doctor

BOOT = 1_800_000_000.0


class SessionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        hist = [
            {"sessionId": "a", "timestamp": (BOOT - 3600) * 1000, "project": "/p/a", "display": "do a"},
            {"sessionId": "b", "timestamp": (BOOT - 7200) * 1000, "project": "/p/b", "display": "do b"},
            {"sessionId": "b", "timestamp": (BOOT - 7000) * 1000, "project": "/p/b", "display": "/exit"},
            {"sessionId": "c", "timestamp": (BOOT - 100 * 3600) * 1000, "project": "/p/c", "display": "too old"},
            {"sessionId": "d", "timestamp": (BOOT + 60) * 1000, "project": "/p/d", "display": "after boot"},
        ]
        (self.home / "history.jsonl").write_text("\n".join(json.dumps(h) for h in hist) + "\nnot json\n")
        proj = self.home / "projects" / "-p-a"
        proj.mkdir(parents=True)
        lines = [{"type": "assistant", "entrypoint": "cli"}, {"type": "user", "entrypoint": "cli"}]
        (proj / "a.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_only_unexited_sessions_inside_window(self) -> None:
        with mock.patch.object(doctor, "CLAUDE", self.home):
            rows = doctor.cut_off_sessions(BOOT, 30)
        self.assertEqual([r["sid"] for r in rows], ["a"])
        self.assertEqual(rows[0]["entrypoint"], "cli")
        self.assertEqual(rows[0]["last_turn"], "user")


class HelpersTest(unittest.TestCase):
    def test_since_seconds(self) -> None:
        self.assertEqual(doctor.since_seconds("30m"), 1800)
        self.assertEqual(doctor.since_seconds("2h"), 7200)
        self.assertEqual(doctor.since_seconds("1d"), 86400)
        with self.assertRaises(SystemExit):
            doctor.since_seconds("2 hours")

    def test_run_reports_missing_binary(self) -> None:
        self.assertIn("not installed", doctor.run(["definitely-not-a-binary-xyz"]))

    def test_boot_verdict_for_forced_restart(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".diag", delete=False) as fh:
            fh.write("Reset count: 0\nBoot faults: rst btn_rst,btn_seq_reset\n")
        out = io.StringIO()
        with (
            mock.patch.object(doctor, "reset_reports", return_value=[Path(fh.name)]),
            mock.patch.object(doctor, "run", return_value="sec = 1800000000"),
            redirect_stdout(out),
        ):
            doctor.cmd_boot(None)
        Path(fh.name).unlink()
        self.assertIn("forced restart", out.getvalue())

    def test_extra_disk_hogs_loaded_from_config(self) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump([{"path": "~/.custom-cache", "why": "custom", "fix": "rm -rf ~/.custom-cache"}], fh)
        try:
            with mock.patch.object(doctor, "EXTRA_HOGS_CONFIG", Path(fh.name)):
                hogs = doctor.load_disk_hogs()
            self.assertEqual(hogs[-1], ("~/.custom-cache", "custom", "rm -rf ~/.custom-cache"))
        finally:
            Path(fh.name).unlink()


if __name__ == "__main__":
    unittest.main()
