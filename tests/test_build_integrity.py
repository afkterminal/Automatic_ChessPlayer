import hashlib
from pathlib import Path
import tempfile
import unittest

from tools.verify_executable import verify


class ExecutableIntegrityTests(unittest.TestCase):
    def test_changed_executable_and_missing_metadata_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            exe = folder / 'starter.exe'
            exe.write_bytes(b'MZ test fixture')
            digest = hashlib.sha256(exe.read_bytes()).hexdigest()
            (folder / 'starter.exe.sha256').write_text(f'{digest}  starter.exe\n')
            with self.assertRaisesRegex(ValueError, 'BUILD_INFO'):
                verify(folder)
            (folder / 'BUILD_INFO.txt').write_text('fixture metadata')
            self.assertEqual(verify(folder), digest)
            exe.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                verify(folder)
