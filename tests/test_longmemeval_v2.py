"""Memory isolation, source fidelity, modality, and actual upstream contracts.

Default tests need no model packages. Set LONGMEMEVAL_V2_ROOT to a checkout for
the optional upstream contract test. That test executes real upstream Memory,
trajectory_store and run_eval code, stubbing only unused baseline imports and
the final model harness call. It never reports a benchmark score.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import patch
import warnings

from benchmarks.longmemeval_v2 import (
    MEMORY_TYPE, PROJECT, MemoryBookBackend, TextOnlyMemoryWarning,
    normalize_params, trajectory_sessions,
)
from memory_book import MemoryBook
from memory_book.segmentation import make_turns


def trajectory(identity="trajectory-a", text="Orion retry delay is 37 seconds."):
    return {"id": identity, "goal": "Inspect retry configuration",
            "start_url": "https://example.test/settings", "outcome": "completed",
            "states": [{"url": "https://example.test/settings", "step": 4,
                        "accessibility_tree": text, "thought": "Read the retry setting.",
                        "action": "click('Save')"}]}


class LongMemEvalV2Tests(unittest.TestCase):
    def backend(self, **params):
        memory = MemoryBookBackend(params)
        self.addCleanup(memory.close)
        return memory

    def test_state_trace_keeps_native_pages_and_includes_original_action(self):
        record = trajectory(text="Orion retry delay\n" + "long content\n" * 900)
        record["answer"] = "forbidden-reference-only"
        record["states"][0]["metadata"] = {"action": "forbidden-metadata-only"}
        native = self.backend(limit=1, budget_chars=2000)
        traced = self.backend(limit=1, budget_chars=2000, packing="state_trace")
        outputs, diagnostics = [], []
        for memory in (native, traced):
            memory.insert(record)
            query = "Orion retry delay"
            context = memory.query(query)
            outputs.append(context[0]["value"])
            diagnostics.append(memory.post_query_hook(query=query, query_image=None, memory_context=context))
        for key in ("source_page_ids", "source_refs"):
            self.assertEqual(diagnostics[0][key], diagnostics[1][key])
        self.assertNotIn("click('Save')", outputs[0])
        self.assertIn("Recorded action:\nclick('Save')", outputs[1])
        self.assertIn("Trajectory: trajectory-a | State index: 0 | Step: 4", outputs[1])
        self.assertNotIn("forbidden-", outputs[1])
        self.assertLessEqual(len(outputs[1]), 2000)
        with tempfile.TemporaryDirectory() as directory:
            traced._save_backend(directory)
            restored = self.backend(limit=1, budget_chars=2000, packing="state_trace")
            restored._load_backend(directory)
            self.assertEqual(outputs[1], restored.query(query)[0]["value"])

    def test_state_trace_omits_oversize_action_and_handles_zero_budget(self):
        record = trajectory(text="Orion retry delay\n" + "page content\n" * 900)
        record["states"][0]["action"] = "retry" * 1000
        for budget in (0, 350, 2000):
            memory = self.backend(limit=1, packing="state_trace", budget_chars=budget)
            memory.insert(record)
            text = "".join(item["value"] for item in memory.query("Orion delay"))
            self.assertNotIn("Recorded action:", text)
            self.assertLessEqual(len(text), budget)

    def test_state_trace_falls_back_to_native_for_oversized_identity(self):
        record = trajectory(identity="z" * 500, text="Orion retry delay\n" + "page content\n" * 900)
        memory = self.backend(limit=1, budget_chars=1000, packing="state_trace")
        native = self.backend(limit=1, budget_chars=1000)
        for item in (memory, native):
            item.insert(record)
        query = "Orion retry delay"
        context = memory.query(query)
        self.assertEqual(context, native.query(query))
        md = memory.post_query_hook(query=query, query_image=None, memory_context=context)
        self.assertEqual(md["packing_diagnostics"]["fallback"], "headers-over-budget")

    def test_release_check_rejects_partial_changed_and_reordered_haystacks(self):
        from benchmarks.longmemeval_v2_check import validate_inputs
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            inputs = run / "runtime_inputs"
            inputs.mkdir()
            stacks = {"a": ["s1", "s2"], "b": ["s2", "s1"]}
            rows = [{"id": k, "question": f"Query {k}", "image": None} for k in stacks]
            runtime = [{k: v for k, v in row.items() if k != "image"} for row in rows]
            (inputs / "memory_config.json").write_text(json.dumps({
                "memory_type": MEMORY_TYPE, "memory_params": {"packing": "state_trace"}}))
            for altered in (runtime[:1], runtime[:1] * 2, [runtime[0], dict(runtime[1], question="changed")]):
                (inputs / "questions.json").write_text(json.dumps(altered))
                with self.assertRaisesRegex(ValueError, "questions"):
                    validate_inputs(run, rows, stacks)
            (inputs / "questions.json").write_text(json.dumps(runtime))
            (inputs / "haystack.json").write_text(json.dumps(dict(stacks, b=stacks["a"])))
            with self.assertRaisesRegex(ValueError, "ordered haystack"):
                validate_inputs(run, rows, stacks)
            (inputs / "haystack.json").write_text(json.dumps(stacks))
            self.assertEqual(validate_inputs(run, rows, stacks)["packing"], "state_trace")

    def test_same_trajectory_ids_are_isolated_between_haystacks(self):
        left, right = self.backend(), self.backend()
        left.insert(trajectory(text="Orion retry delay is 37 seconds."))
        right.insert(trajectory(text="Orion retry delay is 91 seconds."))
        self.assertNotEqual(left._db_path, right._db_path)
        self.assertIn("37 seconds", json.dumps(left.query("Orion retry delay")))
        self.assertNotIn("91 seconds", json.dumps(left.query("Orion retry delay")))
        self.assertIn("91 seconds", json.dumps(right.query("Orion retry delay")))

    def test_gold_and_arbitrary_nested_metadata_never_enter_memory(self):
        record = trajectory()
        record.update(answer="gold-canary", question_type="type-canary",
                      evidence=["evidence-canary"], metadata={"answer": "metadata-canary"})
        record["states"][0].update(has_answer=True, answer="state-canary",
                                  arbitrary={"text": "nested-canary"})
        before = deepcopy(record)
        memory = self.backend()
        memory.insert(record)
        with memory._book() as book:
            stored = json.dumps(book.export())
        for secret in ("gold-canary", "type-canary", "evidence-canary", "metadata-canary",
                       "state-canary", "nested-canary", "has_answer"):
            self.assertNotIn(secret, stored)
        self.assertEqual(record, before)
        self.assertIn("Orion retry delay is 37 seconds.", stored)

    def test_real_legacy_schema_preserves_actions_steps_and_observations(self):
        record = {"id": "legacy", "metadata": {"original_goal": ["Inspect", "Orion"]},
                  "content": [{"url": "https://example.test/", "step": 7,
                               "action": "click('retry')", "thoughts": "Retry detail",
                               "observation": {"text": "The limit is 37.",
                                               "answer": "hidden-canary"}}]}
        identity, rows, images = trajectory_sessions(record)
        stored = json.dumps(rows)
        self.assertEqual((identity, images), ("legacy", 0))
        for expected in ("Inspect Orion", "Step: 7", "click('retry')", "The limit is 37."):
            self.assertIn(expected, stored)
        self.assertNotIn("hidden-canary", stored)

    def test_invalid_later_state_is_rejected_before_any_insert(self):
        memory = self.backend()
        bad = trajectory()
        bad["states"].append({"url": "https://example.test/", "text": {"answer": "bad"}})
        with self.assertRaisesRegex(ValueError, "text must be a string"):
            memory.insert(bad)
        with memory._book() as book:
            self.assertEqual(book.stats()["sessions"], 0)
        memory.insert(trajectory())
        self.assertIn("37 seconds", json.dumps(memory.query("Orion retry delay")))

    def test_duplicate_trajectory_cannot_replace_existing_evidence(self):
        memory = self.backend()
        memory.insert(trajectory())
        with self.assertRaisesRegex(ValueError, "Duplicate trajectory"):
            memory.insert(trajectory(text="Orion retry delay is 91 seconds."))
        self.assertNotIn("91 seconds", json.dumps(memory.query("Orion retry delay")))

    def test_default_image_policy_rejects_before_indexing(self):
        memory = self.backend()
        record = trajectory()
        record["states"][0]["screenshot"] = "screenshots/trajectory-a/0.png"
        with self.assertRaisesRegex(ValueError, "screenshots"):
            memory.insert(record)
        with memory._book() as book:
            self.assertEqual(book.stats()["sessions"], 0)
        with self.assertRaisesRegex(ValueError, "Image query"):
            memory.query("Orion", query_image="query.png")

    def test_explicit_text_only_records_modality_loss_without_reading_image(self):
        memory = self.backend(image_policy="text_only")
        record = trajectory()
        record["states"][0]["screenshot"] = "not-opened.png"
        with self.assertWarns(TextOnlyMemoryWarning):
            memory.insert(record)
        result = memory.query("Orion retry delay", query_image="query-not-opened.png")
        metadata = memory.post_query_hook(query="Orion", query_image="query-not-opened.png",
                                          memory_context=result)
        self.assertEqual(metadata["omitted_screenshots"], 1)
        self.assertTrue(metadata["query_image_present"])
        self.assertFalse(metadata["query_image_used_for_retrieval"])
        self.assertEqual({row["type"] for row in result}, {"text"})

    def test_output_budget_and_source_refs_are_real_memorybook_results(self):
        memory = self.backend(budget_chars=700, max_page_chars=300, min_page_chars=0)
        memory.insert(trajectory())
        result = memory.query("Orion retry delay")
        self.assertLessEqual(sum(len(row["value"]) for row in result), 700)
        self.assertIn("37 seconds", json.dumps(result))
        meta = memory.post_query_hook(query="Orion", query_image=None, memory_context=result)
        self.assertEqual(meta["packing"], "native")
        self.assertTrue(meta["source_refs"])
        self.assertEqual({ref["project"] for ref in meta["source_refs"]}, {PROJECT})
        with memory._book() as book:
            for page_id in meta["source_page_ids"]:
                self.assertTrue(book.read(page_id, project=PROJECT)["content"])

    def test_complete_turn_packing_returns_bounded_original_source_turns(self):
        memory = self.backend(packing="complete_turn", budget_chars=800, limit=25,
                              segmentation="turn")
        memory.insert(trajectory())
        result = memory.query("Orion retry delay")
        context = "".join(row["value"] for row in result)
        self.assertLessEqual(len(context), 800)
        self.assertIn("Orion retry delay is 37 seconds.", context)
        meta = memory.post_query_hook(query="Orion retry delay", query_image=None,
                                      memory_context=result)
        self.assertEqual(meta["packing"], "complete_turn")
        diagnostics = meta["packing_diagnostics"]
        self.assertNotIn("fallback", diagnostics)
        self.assertGreater(diagnostics["complete_turn_candidates"], 0)
        self.assertEqual(diagnostics["candidate_limit"], 25)
        self.assertTrue(meta["source_refs"])
        with memory._book() as book:
            for ref in meta["source_refs"]:
                self.assertEqual(ref["project"], PROJECT)
                original = make_turns(book.get_session(PROJECT, ref["session_id"])["messages"])
                turn = original[ref["turn_index"]]
                self.assertEqual((ref["turn_start"], ref["turn_end"]), (0, len(turn.content)))
                self.assertIn(turn.content, context)

    def test_fast_packing_preserves_context_and_has_distinct_snapshot_configuration(self):
        reference = self.backend(packing="complete_turn", budget_chars=800, limit=25,
                                 segmentation="turn")
        fast = self.backend(packing="complete_turn_fast", budget_chars=800, limit=25,
                            segmentation="turn")
        reference.insert(trajectory())
        fast.insert(trajectory())
        query = "Orion retry delay"
        expected = reference.query(query)
        actual = fast.query(query)
        self.assertEqual(actual, expected)
        expected_meta = reference.post_query_hook(query=query, query_image=None,
                                                  memory_context=expected)
        actual_meta = fast.post_query_hook(query=query, query_image=None,
                                          memory_context=actual)
        self.assertEqual(actual_meta["packing"], "complete_turn_fast")
        for field in ("packing_diagnostics", "source_refs", "source_page_ids"):
            self.assertEqual(actual_meta[field], expected_meta[field])
        self.assertNotEqual(reference.memory_config, fast.memory_config)

    def test_parallel_shared_haystack_queries_use_separate_sqlite_connections(self):
        memory = self.backend()
        memory.insert(trajectory())
        with ThreadPoolExecutor(max_workers=3) as pool:
            outputs = list(pool.map(memory.query, ["Orion retry delay"] * 6))
        self.assertTrue(all("37 seconds" in json.dumps(out) for out in outputs))

    def test_failed_write_poisoning_prevents_partial_memory_from_being_served(self):
        memory = self.backend()
        original = MemoryBook.ingest
        calls = []

        def fail_on_state(book, payload):
            calls.append(payload)
            if len(calls) == 2:
                raise OSError("synthetic disk failure")
            return original(book, payload)

        with patch.object(MemoryBook, "ingest", fail_on_state):
            with self.assertRaisesRegex(OSError, "synthetic disk failure"):
                memory.insert(trajectory())
        with self.assertRaisesRegex(RuntimeError, "failed"):
            memory.query("Orion")

    def test_snapshot_restores_without_cross_instance_state_and_detects_damage(self):
        original, loaded, damaged = self.backend(), self.backend(), self.backend()
        original.insert(trajectory())
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            original._save_backend(target)
            loaded._load_backend(target)
            self.assertEqual(original.query("Orion retry delay"), loaded.query("Orion retry delay"))
            original.insert(trajectory("other", "Other retry delay is 82 seconds."))
            with loaded._book() as book:
                self.assertNotIn("82 seconds", json.dumps(book.export()))
            with (target / "memory_book.sqlite3").open("ab") as stream:
                stream.write(b"damage")
            with self.assertRaisesRegex(ValueError, "damaged"):
                damaged._load_backend(target)

    def test_snapshot_configuration_changes_require_rebuild(self):
        saved = self.backend().memory_config
        same = MemoryBookBackend.reconcile_loaded_memory_config(
            saved, {"memory_type": MEMORY_TYPE, "memory_params": {}})
        self.assertEqual(saved, same)
        for changed in ({"limit": 1}, {"packing": "complete_turn"}):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "settings differ"):
                MemoryBookBackend.reconcile_loaded_memory_config(
                    saved, {"memory_type": MEMORY_TYPE, "memory_params": changed})
        complete = self.backend(packing="complete_turn").memory_config
        self.assertEqual(complete, MemoryBookBackend.reconcile_loaded_memory_config(
            complete, {"memory_type": MEMORY_TYPE, "memory_params": {"packing": "complete_turn"}}))
        with self.assertRaisesRegex(ValueError, "settings differ"):
            MemoryBookBackend.reconcile_loaded_memory_config(
                complete, {"memory_type": MEMORY_TYPE, "memory_params": {}})
        legacy = deepcopy(saved)
        del legacy["memory_params"]["packing"]
        self.assertEqual(saved, MemoryBookBackend.reconcile_loaded_memory_config(legacy, saved))

    def test_empty_budget_and_unmatched_questions_do_not_invent_evidence(self):
        empty_budget = self.backend(budget_chars=0)
        empty_budget.insert(trajectory())
        self.assertEqual(empty_budget.query("Orion retry delay"), [])
        self.assertEqual(self.backend().query("unobserved secret"), [])

    def test_unknown_configuration_and_invalid_shapes_fail_closed(self):
        for params in ({"answer": "gold"}, {"limit": True}, {"budget_chars": -1},
                       {"segmentation": []}, {"image_policy": "silent"},
                       {"packing": "unknown"}, {"packing": []}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                normalize_params(params)
        for update in ({"states": []}, {"goal": {"answer": "gold"}}, {"id": ""}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                trajectory_sessions({**trajectory(), **update})

    def test_close_is_idempotent_and_never_reopens_temporary_archive(self):
        memory = self.backend()
        directory = memory._db_path.parent
        memory.close()
        memory.close()
        self.assertFalse(directory.exists())
        with self.assertRaisesRegex(RuntimeError, "closed"):
            memory.query("Orion")

    @unittest.skipUnless(os.environ.get("LONGMEMEVAL_V2_ROOT"), "Set LONGMEMEVAL_V2_ROOT for upstream contract checks")
    def test_actual_upstream_registry_trajectory_and_runner_contracts(self):
        # Import stubs below affect only this subprocess and only uncalled
        # baseline implementations. The upstream Memory code is unmodified.
        script = textwrap.dedent('''
            import json, os, sys, tempfile, types, warnings
            from pathlib import Path
            upstream = Path(os.environ["LONGMEMEVAL_V2_ROOT"]).resolve()
            sys.path.insert(0, str(upstream))
            for module, name in {"codex": "CodexMemory", "agentrunbook_c": "AgentRunbookC",
                    "agentrunbook_c_v2": "AgentRunbookCV2", "agentrunbook_r": "AgentRunbookR",
                    "rag": "RagMemory"}.items():
                stub = types.ModuleType("memory_modules." + module)
                setattr(stub, name, type(name, (), {}))
                sys.modules[stub.__name__] = stub
            from benchmarks.longmemeval_v2 import register_with_upstream, run_upstream, MEMORY_TYPE
            from memory_modules.memory import Memory, build_memory, save_memory, load_memory
            from memory_modules.trajectory_store import prepare_trajectory_insert
            from tests.test_longmemeval_v2 import trajectory
            cls = register_with_upstream()
            assert issubclass(cls, Memory)
            assert cls is register_with_upstream()
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / "screenshot.png").write_bytes(b"synthetic existence-only screenshot")
                record = trajectory()
                record["states"][0]["screenshot"] = "screenshot.png"
                prepared = prepare_trajectory_insert(record, trajectories_root_dir=root)
                assert prepared.simplified["states"][0]["text"] == record["states"][0]["accessibility_tree"]
                params = {"image_policy": "text_only", "packing": "complete_turn"}
                memory = build_memory({"memory_type": MEMORY_TYPE, "memory_params": params})
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    memory.insert(record)
                    memory.set_query_context(query_invocation_id="random-run-local-id")
                    assert set(memory.get_query_context()) == {"query_invocation_id"}
                    result = memory.query("Orion retry delay")
                    memory.clear_query_context()
                    save_memory(memory, root / "saved")
                    restored = load_memory(root / "saved", requested_config={"memory_type": MEMORY_TYPE, "memory_params": params})
                assert restored.query("Orion retry delay") == result
                assert restored.memory_params["packing"] == "complete_turn"
                try:
                    load_memory(root / "saved", requested_config={"memory_type": MEMORY_TYPE,
                                "memory_params": {**params, "packing": "native"}})
                except ValueError as exc:
                    assert "settings differ" in str(exc)
                else:
                    raise AssertionError("Loading a snapshot with different packing must fail")
                restored.close()
                memory.close()
                # Real upstream run_eval materializes runtime inputs and
                # forwards defaults. A call-capture prevents model/API calls.
                data = root / "data"
                data.mkdir()
                (data / "haystacks").mkdir()
                (data / "questions.jsonl").write_text(json.dumps({"id": "q1", "domain": "web", "question": "Orion retry delay?"}) + "\\n")
                (data / "haystacks/lme_v2_small.json").write_text(json.dumps({"q1": ["trajectory-a"]}))
                captured = []
                harness = types.ModuleType("evaluation.harness")
                harness.main = lambda: captured.append(list(sys.argv))
                sys.modules["evaluation.harness"] = harness
                run_upstream(upstream, params, ["--data-root", str(data), "--domain", "web",
                             "--tier", "small", "--output-dir", str(root / "ai_memory_book_web_small")])
                args = captured[0]
                def value(flag): return args[args.index(flag) + 1]
                assert value("--model") == "Qwen/Qwen3.5-9B"
                assert value("--api-key-env") == "READER_API_KEY"
                assert value("--evaluator-api-key-env") == "OPENAI_API_KEY"
                assert value("--evaluator-model") == "gpt-5.2"
                assert value("--memory-context-max-tokens") == "200000"
                assert value("--reader-max-concurrent-requests") == "16"
                config = json.loads(Path(value("--memory-config-path")).read_text())
                assert config["memory_type"] == MEMORY_TYPE
                assert config["memory_params"]["image_policy"] == "text_only"
                assert config["memory_params"]["packing"] == "complete_turn"
                try:
                    run_upstream(upstream, params, ["--data-root", str(data), "--domain", "web",
                                 "--output-dir", str(root / "ai_memory_book_web_small")])
                except FileExistsError:
                    pass
                else:
                    raise AssertionError("Existing outputs must never mix with a new run")
            print("upstream-contract-ok; no model or scoring calls")
        ''')
        result = subprocess.run([sys.executable, "-c", script], cwd=Path(__file__).parents[1],
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("upstream-contract-ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
