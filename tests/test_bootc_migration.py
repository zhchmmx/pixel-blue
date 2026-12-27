from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
bridge = runpy.run_path(str(root / "system_files/usr/libexec/pixel-blue-migrate.py"))
plan = bridge["plan"]
migrate = bridge["migrate"]


def host(image, policy=None):
    ref = {"image": image, "transport": "registry"}
    if policy:
        ref["signature"] = policy
    return {"spec": {"image": ref}, "status": {"booted": {"image": {"image": ref}}}}


class Migration(unittest.TestCase):
    def test_channels(self):
        for prefix in ("ghcr.io", "mirror.example:5000/cache/ghcr.io"):
            for tag in ("latest", "testing"):
                for repo in ("pixel-blue", "pixel-blue-china"):
                    old = f"{prefix}/zhchmmx/{repo}:{tag}"
                    china = repo.endswith("-china")
                    args = [] if china else ["--enforce-container-sigpolicy"]
                    for mode in ((None, "insecure") if china else ("containerPolicy",)):
                        with self.subTest(old=old, mode=mode):
                            self.assertEqual(plan(host(old, mode)), ["bootc", "switch", *args,
                                             f"{prefix}/zhoneworks/{repo}:{tag}"])

    def test_skip(self):
        for name in ("other:latest", "pixel-blue:20261226.488", "pixel-blue@sha256:123",
                     "pixel-blue-china:latest@sha256:abc"):
            self.assertIsNone(plan(host("ghcr.io/zhchmmx/" + name)))
        old = "ghcr.io/zhchmmx/pixel-blue-china:latest"
        self.assertIsNone(plan(host(old, "containerPolicy")))
        self.assertIsNone(plan(host(old.replace("zhchmmx", "zhoneworks"))))
        for section, key, value in (("spec", "bootOrder", "rollback"),
                                    ("status", "staged", {"image": {}}),
                                    ("spec", "image", None)):
            h = host(old)
            h[section][key] = value
            self.assertIsNone(plan(h))

    def test_retry_then_rollback(self):
        h = host("ghcr.io/zhchmmx/pixel-blue-china:latest")
        with tempfile.TemporaryDirectory() as folder, patch.object(subprocess, "run") as run:
            done = Path(folder) / "done"
            with patch.dict(migrate.__globals__, DONE=done, read_host=lambda: h):
                run.side_effect = subprocess.CalledProcessError(1, "bootc")
                with self.assertRaises(subprocess.CalledProcessError):
                    migrate()
                self.assertFalse(done.exists())
                run.side_effect = None
                migrate()
                self.assertTrue(done.exists())
                migrate()
                self.assertEqual(run.call_count, 2)


if __name__ == "__main__":
    unittest.main()
