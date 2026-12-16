"""Run entirely offline. All account, remote-ref and write operations are mocked."""

import json
import unittest
from unittest.mock import patch

import submit


class SubmissionTests(unittest.TestCase):
    def test_offline_by_default(self):
        with (
            patch.object(submit, "gh", side_effect=AssertionError),
            patch("sys.argv", ["submit.py"]),
            patch("builtins.print") as out,
        ):
            submit.main()
            self.assertEqual(out.call_count, 4)

    def test_permit_only_prior_merged_adapter(self):
        spec = submit.check("ade")
        merged = json.dumps(
            [8, "Afloat16", "Afloat16:old", "AI-Memory-Book", "2026-12-01"]
        )
        with patch.object(submit, "gh", return_value=merged):
            submit.duplicate("ade", spec)
        for row in (
            [8, "Afloat16", "a", "Initial", None],
            [12, "Afloat16", "new", "Upgrade", "2026-12-16"],
            [13, "other", spec["head"], "Update", None],
            [14, "other", "x", "Add AI_Memory_Book", None],
        ):
            with (
                patch.object(
                    submit, "gh", return_value=merged + "\n" + json.dumps(row)
                ),
                self.assertRaises(ValueError),
            ):
                submit.duplicate("ade", spec)

    def test_account_and_upstream_guards(self):
        for responses in (
            [{"login": "other"}],
            [{"login": "Afloat16"}, {"object": {"sha": "future"}}],
        ):
            with (
                patch.object(submit, "get", side_effect=responses),
                patch.object(submit, "publish_patch", side_effect=AssertionError),
                self.assertRaises(ValueError),
            ):
                submit.submit("benchd", submit.check("benchd"))

    def test_ref_and_parent_guards(self):
        with (
            patch.object(submit, "branch_sha", return_value="wrong"),
            self.assertRaises(ValueError),
        ):
            submit.verify_head(submit.check("coldstack"), "repo", "branch")
        entry = submit.check("memorystackbench")
        obj = {"tree": {"sha": entry["tree"]}, "parents": [{"sha": "wrong"}]}
        with (
            patch.object(submit, "branch_sha", return_value="test"),
            patch.object(submit, "get", return_value=obj),
            self.assertRaises(ValueError),
        ):
            submit.verify_head(entry, "repo", "branch")

    def test_signed_branch_cannot_be_rewritten(self):
        entry = submit.check("coldstack")
        answer = {"head": {"sha": entry["commit"]}, "html_url": "example"}
        with (
            patch.object(submit, "preflight") as check,
            patch.object(submit, "fork_for", return_value="repo") as fork,
            patch.object(submit, "branch_sha", return_value=entry["commit"]),
            patch.object(submit, "publish_patch", side_effect=AssertionError),
            patch.object(submit, "gh", return_value=json.dumps(answer)) as gh,
            patch("builtins.print"),
        ):
            submit.submit("coldstack", entry)
            self.assertEqual(check.call_count, 2)
            fork.assert_called_once_with("coldstack", entry, False)
            self.assertEqual(gh.call_count, 1)
            self.assertIn("head=" + entry["head"], gh.call_args.args)
