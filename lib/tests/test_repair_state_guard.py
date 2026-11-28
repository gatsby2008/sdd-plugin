"""Unit tests for the PreToolUse repair-state-guard hook.

The hook lives in hooks/ (not a package), loaded by path.
"""
import importlib.util
import json
import os
import subprocess
import sys
import unittest

SDD_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_HOOK_PATH = os.path.join(SDD_DIR, "hooks", "repair-state-guard.py")

_spec = importlib.util.spec_from_file_location("repair_state_guard", _HOOK_PATH)
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)

STATE = ".git/sdd-repair-main-1a2b3c4d.json"
STAMP = ".specwork/_state/lead-dedupe-validated.json"


class TestBashDenied(unittest.TestCase):
    def _deny(self, cmd):
        self.assertTrue(g.command_writes_protected(cmd), cmd)

    def test_delete_state(self):
        self._deny("rm " + STATE)
        self._deny("rm -f .git/sdd-repair-*")

    def test_globs_into_git_dir(self):
        self._deny("rm .git/sdd*")
        self._deny("rm .git/*.json")

    def test_overwrite_state(self):
        self._deny("echo '{}' > " + STATE)
        self._deny("cat /tmp/x | tee " + STATE)
        self._deny("cat other.json > " + STAMP)

    def test_edit_stamp(self):
        self._deny("rm " + STAMP)
        self._deny("sed -i '' 's/repair_pending/x/' " + STAMP)
        self._deny("mv /tmp/fake.json " + STAMP)

    def test_inline_python(self):
        self._deny("python3 -c \"import os; os.remove('{}')\"".format(STATE))

    def test_owner_name_in_a_comment_does_not_allow(self):
        self._deny("rm {}  # validation.py".format(STAMP))

    def test_compound_command(self):
        self._deny("python3 lib/repair.py status && rm " + STATE)


class TestBashAllowed(unittest.TestCase):
    def _allow(self, cmd):
        self.assertFalse(g.command_writes_protected(cmd), cmd)

    def test_owner_scripts(self):
        self._allow("python3 ${CLAUDE_PLUGIN_ROOT}/lib/repair.py red")
        self._allow('[ -n "$SLUG" ] && python3 ${CLAUDE_PLUGIN_ROOT}/lib/validation.py record "$SLUG"')
        self._allow("./lib/repair.py reset")

    def test_reads(self):
        self._allow("cat " + STATE)
        self._allow("cat {} 2>/dev/null".format(STAMP))
        self._allow("ls .specwork/_state/")
        self._allow("jq . " + STAMP)

    def test_pipeline_cleanup_and_rename(self):
        self._allow("rm -rf .specwork/")
        self._allow('find .specwork -type f -name "${OLD_SLUG}-*" -print0 | while IFS= read -r -d \'\' f; do '
                    'mv "$f" "$dir/$new_base"; done')

    def test_unrelated(self):
        self._allow("git status")
        self._allow("rm build/tmp.json")
        self._allow("ls .git/hooks")
        self._allow("")


class TestFileTools(unittest.TestCase):
    def _payload(self, tool, path):
        return {"tool_name": tool, "tool_input": {"file_path": path}}

    def test_denied(self):
        for tool in ("Edit", "Write", "MultiEdit"):
            self.assertTrue(g.decide(self._payload(tool, "/repo/" + STATE)))
            self.assertTrue(g.decide(self._payload(tool, "/repo/" + STAMP)))
        self.assertTrue(g.decide(self._payload("Write", "C:\\repo\\.git\\sdd-repair-main-1.json")))

    def test_allowed(self):
        self.assertEqual(g.decide(self._payload("Edit", "/repo/src/app.py")), "")
        self.assertEqual(g.decide(self._payload("Write", "/repo/.specwork/_spec/x-spec.md")), "")

    def test_other_tools_ignored(self):
        self.assertEqual(g.decide({"tool_name": "Read", "tool_input": {"file_path": STATE}}), "")


class TestEntrypoint(unittest.TestCase):
    def _run(self, payload):
        return subprocess.run([sys.executable, _HOOK_PATH], input=payload,
                              capture_output=True, text=True)

    def test_deny_exits_2_with_reason(self):
        r = self._run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "rm " + STATE}}))
        self.assertEqual(r.returncode, 2)
        self.assertIn("repair-state guard", r.stderr)
        self.assertIn("repair.py reset", r.stderr)

    def test_allow_exits_0(self):
        r = self._run(json.dumps({"tool_name": "Bash", "tool_input": {"command": "git status"}}))
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_bad_payload_fails_open(self):
        self.assertEqual(self._run("not json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
