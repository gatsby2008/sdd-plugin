"""The discard command in skills/close/SKILL.md keeps the project's rules.

The skill is prose the model runs, so the test extracts the command from it.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def discard_command():
    text = (ROOT / "skills" / "close" / "SKILL.md").read_text(encoding="utf-8")
    return re.search(r"```bash\n(git restore -- .*?)```", text, re.S).group(1)


class TestCloseDiscard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.write("app.txt", "v1")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       cwd=self.repo, check=True, capture_output=True)

    def write(self, rel, content):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def read(self, rel):
        return (self.repo / rel).read_text()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "base")

    def discard(self):
        subprocess.run(["bash", "-c", discard_command()], cwd=self.repo, check=True,
                       capture_output=True, env=os.environ.copy())

    def test_keeps_edited_and_new_rules_and_drops_the_rest(self):
        self.write(".claude/rules/leads.md", "v1")
        self.write(".claude/service-rules.md", "v1")
        self.commit()
        for rel in ("app.txt", ".claude/rules/leads.md", ".claude/service-rules.md"):
            self.write(rel, "v2")
        self.write(".claude/rules/new.md", "new")
        self.write("junk.txt", "junk")
        self.discard()
        self.assertEqual(self.read(".claude/rules/leads.md"), "v2")
        self.assertEqual(self.read(".claude/service-rules.md"), "v2")
        self.assertEqual(self.read(".claude/rules/new.md"), "new")
        self.assertEqual(self.read("app.txt"), "v1")
        self.assertFalse((self.repo / "junk.txt").exists())

    def test_keeps_rules_when_the_whole_claude_directory_is_untracked(self):
        self.commit()
        self.write(".claude/rules/new.md", "new")
        self.discard()
        self.assertEqual(self.read(".claude/rules/new.md"), "new")


if __name__ == "__main__":
    unittest.main()
