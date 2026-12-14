"""Negative controls for the mandatory contract runner, without AMB dependencies.

These small unittest fixtures test collection and exit gates. They do not
replace, mock or count as the separate real native-provider contracts.
"""
import io
from pathlib import Path
import tempfile
import textwrap
import unittest
import uuid

from benchmarks.run_amb_current_contracts import collect_files, execute_suite


class MandatoryContractRunnerTests(unittest.TestCase):
    def fixture(self, source):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / "test_fixture.py"
        path.write_text(textwrap.dedent(source), encoding="utf-8")
        return path

    def collect(self, source, minimum=1, exact=None):
        return collect_files([self.fixture(source)], uuid.uuid4().hex, minimum, exact)

    def run_fixture(self, source):
        suite, ids = self.collect(source)
        return execute_suite(suite, ids, io.StringIO())

    def test_complete_real_unittest_execution_passes(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                def test_a(self): self.assertEqual(2 + 3, 5)
                def test_b(self): self.assertTrue(True)
        """)
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["tests_run"], 2)
        self.assertEqual(result["successes"], 2)
        self.assertEqual(result["success_ids"], result["collected_ids"])

    def test_empty_collection_and_missing_files_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "No contract test files"):
            collect_files([], "empty", 1)
        with self.assertRaisesRegex(ValueError, "empty or below"):
            self.collect("import unittest\n")
        missing = self.fixture("import unittest\n").with_name("missing.py")
        with self.assertRaisesRegex(ValueError, "missing"):
            collect_files([missing], "missing", 1)

    def test_import_error_is_not_an_optional_dependency_skip(self):
        with self.assertRaisesRegex(ImportError, "required dependency unavailable"):
            self.collect("raise ImportError('required dependency unavailable')\n")

    def test_fewer_than_required_or_changed_pinned_count_is_rejected(self):
        source = """
            import unittest
            class Cases(unittest.TestCase):
                def test_a(self): pass
        """
        with self.assertRaisesRegex(ValueError, "below"):
            self.collect(source, minimum=2)
        with self.assertRaisesRegex(ValueError, "Pinned contract test count changed"):
            self.collect(source, exact=2)

    def test_duplicate_ids_cannot_satisfy_minimum_count(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.collect("""
                import unittest
                class Cases(unittest.TestCase):
                    def test_a(self): pass
                def load_tests(loader, tests, pattern):
                    test = Cases('test_a')
                    return unittest.TestSuite([test, test])
            """, minimum=2)

    def test_skipped_method_is_a_failed_gate(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                @unittest.skip('missing adapter')
                def test_a(self): pass
        """)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["skips"], 1)
        self.assertIn("skips", result["gate_issues"])

    def test_skipped_class_setup_is_incomplete_and_failed(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                @classmethod
                def setUpClass(cls): raise unittest.SkipTest('no native backend')
                def test_a(self): pass
        """)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["tests_run"], 0)
        self.assertIn("empty or incomplete execution", result["gate_issues"])

    def test_skipped_subtest_cannot_hide_inside_a_running_test(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                def test_a(self):
                    with self.subTest(case='required'):
                        self.skipTest('missing required fixture')
        """)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["tests_run"], 1)
        self.assertEqual(result["skips"], 1)

    def test_expected_failure_is_not_a_passing_contract(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                @unittest.expectedFailure
                def test_a(self): self.fail('unresolved regression')
        """)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["expected_failures"], 1)

    def test_unexpected_success_is_a_failed_gate(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                @unittest.expectedFailure
                def test_a(self): pass
        """)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["unexpected_successes"], 1)

    def test_failures_and_errors_retain_details(self):
        result = self.run_fixture("""
            import unittest
            class Cases(unittest.TestCase):
                def test_a(self): self.fail('source mismatch')
                def test_b(self): raise RuntimeError('native operation failed')
        """)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["failures"], 1)
        self.assertEqual(result["errors"], 1)
        self.assertIn("source mismatch", result["failure_details"][0]["traceback"])
        self.assertIn("native operation failed", result["error_details"][0]["traceback"])

    def test_executing_less_than_the_collected_inventory_is_rejected(self):
        suite, ids = self.collect("""
            import unittest
            class Cases(unittest.TestCase):
                def test_a(self): pass
        """)
        result = execute_suite(suite, ids + ["missing.Case.test_b"], io.StringIO())
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("empty or incomplete execution", result["gate_issues"])


if __name__ == "__main__":
    unittest.main()
