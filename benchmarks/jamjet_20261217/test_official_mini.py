"""Run offline against the pinned evaluate_qa.py next to this test."""
import ast
import hashlib
from pathlib import Path
import tempfile
import unittest
from official_mini import MODEL, SHA256, label, load_prompt, payload

SOURCE = Path(__file__).with_name("evaluate_qa.py")
TASKS = ("single-session-user", "single-session-assistant", "multi-session",
         "temporal-reasoning", "knowledge-update", "single-session-preference")


class MiniTests(unittest.TestCase):
    def test_requests(self):
        fn = load_prompt(SOURCE)
        source = SOURCE.read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), SHA256)
        parsed = ast.parse(source)
        parsed.body = [n for n in parsed.body if not isinstance(n, ast.FunctionDef)]
        assignments = {n.targets[0].id: n.value for n in ast.walk(parsed)
                       if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}
        model = ast.literal_eval(assignments["model_zoo"])["gpt-4o-mini"]
        self.assertEqual(model, (MODEL, "openai"))
        for task in TASKS:
            for abstain in (False, True):
                qid = "sample_abs_01" if abstain else "sample_01"
                ref = dict(question_type=task, question_id=qid, question="What did I wear?",
                           answer="blue scarf")
                prediction = "I wore a blue scarf."
                env = dict(get_anscheck_prompt=fn, qtype=task, q=ref["question"], ans=ref["answer"],
                           hyp=prediction, entry=ref, metric_model=MODEL, __builtins__={})
                for key in ("prompt", "kwargs"):
                    env[key] = eval(compile(ast.Expression(assignments[key]), str(SOURCE), "eval"), env)
                self.assertEqual(env["kwargs"], payload(fn, ref, prediction))
                self.assertIn("Explanation:" if abstain else
                              "Rubric:" if task == TASKS[-1] else "Correct Answer:", env["prompt"])
                if not abstain and task == TASKS[3]:
                    self.assertIn("off-by-one", env["prompt"])
                if not abstain and task == TASKS[4]:
                    self.assertIn("updated answer", env["prompt"])

    def test_upstream_substring_behavior(self):
        for text, expected in [(" YES\n", True), ("No.", False), ("Yes.", True),
                               ("Yesterday", True), ("no yes", True), ("", False)]:
            self.assertEqual(label(text), expected)
        with self.assertRaises(AttributeError):
            label(None)

    def test_tamper(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "tampered.py"
            path.write_bytes(SOURCE.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "checksum"):
                load_prompt(path)


if __name__ == "__main__":
    unittest.main()
