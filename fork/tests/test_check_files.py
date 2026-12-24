"""Run with: python -m unittest discover fork/tests"""

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check_files

HEADER = "| File | Aggiunte | Tolte | Motivo |\n|---|---|---|---|\n"


class CheckFilesTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.git("init", "-q")
        self.write("app.py", "one\ntwo\n")
        self.write("città.txt", "one\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "upstream")
        self.git("tag", "v1.0.0")
        self.write("fork/FILES.md", HEADER)

    def git(self, *args: str) -> None:
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "core.autocrlf=false"]
        subprocess.run(["git", "-C", str(self.repo), *identity, *args], check=True, capture_output=True)

    def write(self, path: str, text: str) -> None:
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    def check(self) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = check_files.main(["--repo", str(self.repo)])
        return code, output.getvalue()

    def test_new_files_need_no_entry(self) -> None:
        self.write("ours.py", "new\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "fork: add a file")
        self.assertEqual(self.check()[0], 0)

    def test_unlisted_change_fails_before_and_after_commit(self) -> None:
        self.write("app.py", "one\ntwo\nthree\n")
        code, output = self.check()
        self.assertEqual(code, 1)
        self.assertIn("app.py: changed (+1 -0) but not listed", output)
        self.git("commit", "-qam", "change")
        self.assertEqual(self.check()[0], 1)

    def test_listed_change_passes(self) -> None:
        self.write("app.py", "one\ntwo\nthree\n")
        self.write("fork/FILES.md", HEADER + "| `app.py` | 1 | 0 | A hook |\n")
        self.assertEqual(self.check()[0], 0)

    def test_wrong_line_count_fails(self) -> None:
        self.write("app.py", "one\nchanged\nthree\n")
        self.write("fork/FILES.md", HEADER + "| `app.py` | 1 | 0 | A hook |\n")
        code, output = self.check()
        self.assertEqual(code, 1)
        self.assertIn("listed as +1 -0, but it is +2 -1", output)

    def test_deleted_and_renamed_files_fail(self) -> None:
        (self.repo / "app.py").rename(self.repo / "renamed.py")
        self.git("add", "-A")
        code, output = self.check()
        self.assertEqual(code, 1)
        self.assertIn("app.py: changed (+0 -2)", output)

    def test_non_ascii_path_is_reported(self) -> None:
        self.write("città.txt", "one\ntwo\n")
        self.assertIn("città.txt: changed (+1 -0)", self.check()[1])

    def test_base_moves_to_the_release_that_an_update_merged(self) -> None:
        self.git("branch", "fork-branch")
        self.write("app.py", "one\ntwo\nupstream\n")
        self.git("commit", "-qam", "upstream work")
        self.git("tag", "v1.10.0")
        self.git("tag", "v2.0.0-beta")
        self.git("checkout", "-q", "fork-branch")
        self.git("add", "-A")
        self.git("commit", "-qm", "fork: rules")
        self.git("merge", "-q", "--no-ff", "-m", "fork: update", "v1.10.0")
        code, output = self.check()
        self.assertEqual(code, 0, output)
        self.assertIn("against v1.10.0", output)

    def test_stale_and_unexplained_entries_fail(self) -> None:
        self.write("fork/FILES.md", HEADER + "| `app.py` | 1 | 0 |  |\n")
        code, output = self.check()
        self.assertEqual(code, 1)
        self.assertIn("same as upstream", output)
        self.assertIn("no reason", output)


if __name__ == "__main__":
    unittest.main()
