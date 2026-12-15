"""Workflow failures must propagate without damaging retained artifacts."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools import verify


class VerificationTests(unittest.TestCase):
    def test_child_failure_propagates(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            verify.run(sys.executable, '-c', 'raise SystemExit(7)')
        self.assertEqual(7, failure.exception.returncode)

    def test_child_uses_supplied_environment_and_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            environment = dict(os.environ, CJSON5_VERIFY_SENTINEL='retained')
            verify.run(sys.executable, '-c',
                       'import os; from pathlib import Path; '
                       'Path("result").write_text(os.environ["CJSON5_VERIFY_SENTINEL"])',
                       cwd=directory, env=environment)
            self.assertEqual('retained', (Path(directory) / 'result').read_text())

    def test_nonempty_output_rejected_before_build(self):
        with tempfile.TemporaryDirectory() as directory:
            sentinel = Path(directory) / 'keep.whl'
            sentinel.write_bytes(b'existing artifact')
            result = subprocess.run([sys.executable, str(Path(verify.__file__)),
                                     '--output-dir', directory], capture_output=True)
            self.assertNotEqual(0, result.returncode)
            self.assertIn(b'new or empty directory', result.stderr)
            self.assertEqual(b'existing artifact', sentinel.read_bytes())
