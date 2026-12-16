"""Offline contract checks with invented sessions and no model or judge."""

from concurrent.futures import ThreadPoolExecutor
from unittest import TestCase

from amb.base.callback import Callback, Callbacks
from amb.contracts import Conversation, QAPair, Sample, Session, Turn
from src.benchmark import BookBenchmark
from src.memory import BookMemory


def sample_session(word="lavender", sid="private-sid"):
    return Session(
        session_id=sid,
        timestamp="2025-04-12",
        turns=[
            Turn(turn_id="private-turn", speaker="Ada", text=f"I planted {word}."),
            Turn(turn_id="reply", speaker="Kai", text="Keep the beds dry."),
        ],
    )


class AdapterTests(TestCase):
    def setUp(self):
        self.benchmark = BookBenchmark()
        self.memory = self.benchmark.create_system()
        self.memory.setup()
        self.addCleanup(self.memory.teardown)
        self.memory.ingest_session("one", sample_session())

    def test_provenance(self):
        hit = self.memory.search("one", "lavender", k=1)[0]
        self.assertEqual(hit.session_ids, ["private-sid"])
        self.assertIn("private-turn", hit.turn_ids)
        self.assertIn("12 April 2025", hit.content)
        self.assertIn("Ada: I planted lavender.", hit.content)
        self.assertEqual(self.memory.stats()["stored_turns"], 2)

    def test_replacement_and_scope(self):
        self.memory.ingest_session("two", sample_session("basalt"))
        self.assertFalse(self.memory.search("two", "lavender"))
        self.memory.ingest_session("one", sample_session("jasper"))
        self.assertFalse(self.memory.search("one", "lavender"))
        self.assertTrue(self.memory.search("one", "jasper"))
        self.assertTrue(self.memory.search("two", "basalt"))
        self.assertEqual(self.memory.stats()["stored_turns"], 4)

    def test_tool_callback_and_thread_hop(self):
        observed = []

        class Watch(Callback):
            def on_search(self, sample, qa, hits, seconds):
                observed.append((hits, seconds))

        tools = self.benchmark.create_search_toolset(self.memory, "one", k=1)
        qa = QAPair(question_id="q", question="Where is the lavender?")
        sample = Sample(
            sample_id="s",
            dataset="synthetic",
            conversation=Conversation(conversation_id="one"),
        )
        tools.observe(Callbacks([Watch()]), sample, qa)
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = pool.submit(tools.recall, "lavender").result()
            self.assertEqual(pool.submit(tools.recall, "zzabc").result(), [])
        self.assertEqual(len(result), 1)
        self.assertEqual(set(result[0]), {"content", "score"})
        self.assertNotIn("private-", str(result))
        self.assertEqual(tools.num_searches, 2)
        self.assertEqual(len(observed), 2)
        self.assertEqual(observed[0][0][0].session_ids, ["private-sid"])
        self.assertGreaterEqual(observed[0][1], 0)

    def test_k_and_cleanup(self):
        self.memory.ingest_session("one", sample_session("lavender", "second"))
        self.assertEqual(len(self.memory.search("one", "lavender", 1)), 1)
        self.assertEqual(self.memory.search("one", "lavender", 0), [])
        self.memory.teardown()
        self.memory.teardown()
        self.memory.setup()
        self.assertFalse(self.memory.search("one", "lavender"))

    def test_excerpt_provenance_does_not_claim_the_whole_session(self):
        session = Session(
            session_id="split",
            timestamp="not a date",
            turns=[
                Turn(turn_id="left", speaker="Bob", text="sandstone " * 110),
                Turn(turn_id="right", speaker="Lian", text="saffron " * 95),
            ],
        )
        self.memory.ingest_session("two", session)
        hit = self.memory.search("two", "saffron", 1)[0]
        self.assertEqual(hit.session_ids, ["split"])
        self.assertEqual(hit.turn_ids, ["right"])
        self.assertNotIn("not a date", hit.content)
        self.assertNotIn("sandstone", hit.content)

    def test_reject_model_overrides(self):
        self.assertEqual(
            self.memory.models(), {"ingestion_model": None, "embedding_model": None}
        )
        for option in ("model", "embedding_model"):
            with self.assertRaises(ValueError):
                BookMemory(**{option: "openai:unused"})
