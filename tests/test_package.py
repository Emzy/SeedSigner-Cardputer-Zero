import io
from pathlib import PurePosixPath
import tarfile
import unittest

from make_demo import archive


class ArchiveTests(unittest.TestCase):
    def test_explicit_parent_directories_precede_files(self):
        files = {"usr/bin/example": b"demo", "usr/lib/example/probe/__init__.py": b""}
        seen = set()
        with tarfile.open(fileobj=io.BytesIO(archive(files))) as tar:
            for entry in tar:
                path = PurePosixPath(entry.name)
                if path != PurePosixPath("."):
                    self.assertIn(path.parent, seen)
                if entry.isdir():
                    self.assertEqual(entry.mode, 0o755)
                    seen.add(path)
                else:
                    self.assertEqual(entry.mode, 0o755 if path.parent == PurePosixPath("usr/bin") else 0o644)
                    self.assertEqual(tar.extractfile(entry).read(), files.pop(str(path)))
        self.assertFalse(files)
