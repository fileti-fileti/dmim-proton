import contextlib
import io
import os
import json
import tempfile
import unittest

import helpers  # noqa: F401  (puts scripts/ on sys.path)
import idle_nodes

SINFO = """n09|idle|0/128/0/128
n10|allocated|128/0/0/128
n11|drained|0/96/0/96
n12|mixed|112/336/0/448
n05|idle|0/64/0/64
"""


class IdleNodesTest(unittest.TestCase):
    def test_parse_and_filter(self):
        found = idle_nodes.idle_nodes(idle_nodes.parse_sinfo(SINFO), ["n09", "n10", "n11", "n12"])
        self.assertEqual(found, [("n09", "idle", 128, 128), ("n12", "mixed", 336, 448)])

    def _run(self, text, *args):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write(text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = idle_nodes.main(["--machine", "neumann", "--sinfo-file", f.name] + list(args))
        os.unlink(f.name)
        return rc, out.getvalue()

    def test_hook_json_when_idle(self):
        rc, out = self._run(SINFO, "--hook")
        self.assertEqual(rc, 0)
        msg = json.loads(out)
        self.assertIn(idle_nodes.ALERT, msg["systemMessage"])
        self.assertEqual(msg["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("n09 128/128", msg["hookSpecificOutput"]["additionalContext"])

    def test_hook_silent_when_busy(self):
        rc, out = self._run("n09|allocated|128/0/0/128\n", "--hook")
        self.assertEqual((rc, out), (0, ""))

    def test_other_machine_does_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = idle_nodes.main(["--machine", "sdumont", "--hook"])
        self.assertEqual((rc, out.getvalue()), (0, ""))


if __name__ == "__main__":
    unittest.main()
