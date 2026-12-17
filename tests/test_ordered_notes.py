"""Independent adversarial and paraphrase controls for disposable notes."""

from __future__ import annotations

import unittest

from memory_book.ordered_notes import OrderedNotes


class OrderedNotesTests(unittest.TestCase):
    def setUp(self):
        self.notes = OrderedNotes()
        self.addCleanup(self.notes.close)

    def add(self, *messages):
        for text in messages:
            self.notes.remember(text)

    def assert_source(self, query, session, expected, reason="profile"):
        result = self.notes.search(query)
        self.assertIsNotNone(result, query)
        self.assertEqual(result.reason, reason)
        self.assertEqual(result.session_id, str(session))
        self.assertEqual(result.text, expected)
        original = self.notes.book.get_session("notes", str(session))["messages"][0][
            "content"
        ]
        self.assertEqual(original[result.start : result.end], expected)

    def test_place_stated_change_beats_hypotheses_and_guest(self):
        self.add(
            "I live in York.",
            "We relocated to Zürich.",
            "I might move to Hull.",
            "Anya settled in Basel.",
            "I'm moving to Exeter next month.",
        )
        self.assert_source("Where are we based?", 2, "We relocated to Zürich.")

    def test_city_paraphrase_and_unicode_offsets(self):
        self.add("🚲 Résumé. I'm currently based in Málaga. Visits by appointment.")
        self.assert_source(
            "Which city do I reside in?", 1, "I'm currently based in Málaga."
        )

    def test_indirect_and_negated_location_never_assumed(self):
        self.add(
            "My colleague moved to Minsk.",
            "I do not live in Dover.",
            '"I live in Breda."',
            "I live in Oulu?",
            "Could I move to Bath?",
            "I plan to relocate to Cork.",
        )
        self.assertIsNone(self.notes.search("Where do I live?"))

    def test_role_transition_needs_the_matching_acceptance(self):
        self.add(
            "My employer is Coho.",
            "I accepted an engineering role with Winter Park.",
            "I started at Winter.",
            "My roommate started at Winter Park.",
        )
        self.assert_source("Who is my employer?", 1, "My employer is Coho.")
        self.add("I started at Winter Park today.", "Work is rewarding.")
        self.assert_source(
            "Which company do I work for?", 5, "I started at Winter Park today."
        )

    def test_started_at_a_location_is_not_an_employer(self):
        self.add("I started at the trailhead.", "I work on conservation projects.")
        self.assertIsNone(self.notes.search("Where do I work?"))

    def test_job_exit_with_no_new_job(self):
        self.add("I am employed by the harbour.", "I work for Fable.", "I quit my job.")
        self.assertIsNone(self.notes.search("Who is my employer?"))

    def test_no_longer_at_location(self):
        self.add("I reside in Skagen.", "I no longer live in Skagen.")
        self.assertIsNone(self.notes.search("Where do I live?"))

    def test_adjacent_completion_for_other_media(self):
        for activity, media in [
            ("watching", "series"),
            ("playing", "game"),
            ("listening to", "album"),
        ]:
            with self.subTest(activity=activity):
                self.notes.reset()
                self.add(
                    f"I am {activity} ‘Granite Ridge’.",
                    "I finished Granite Ridge. I began ‘Kite Runner’.",
                )
                self.assert_source(
                    f"Which {media} am I {activity}?", 2, "I began ‘Kite Runner’."
                )

    def test_different_work_completed_does_not_switch(self):
        self.add("I am watching 'Lake'.", "Finished Lakeshore! Started 'Moor'.")
        self.assert_source("What am I watching?", 1, "I am watching 'Lake'.")

    def test_no_cross_note_inheritance_of_titles(self):
        self.add("I am playing 'Compass'.", "I completed Compass.", "I started 'Span'.")
        self.assertIsNone(self.notes.search("What game am I playing?"))

    def test_unrelated_clause_breaks_continuity(self):
        self.add(
            "I am watching 'Star'.",
            "I completed Star. I went climbing. I started 'Sky'.",
        )
        self.assertIsNone(self.notes.search("What am I watching?"))

    def test_name_binding_and_role_aliases(self):
        for animal, kind in [
            ("kitten", "cat"),
            ("bunny", "rabbit"),
            ("foal", "horse"),
            ("parrot", "bird"),
        ]:
            with self.subTest(animal=animal):
                self.notes.reset()
                self.add(
                    f"We rescued a small {animal} called Sky.",
                    f"My colleague adopted a {animal} named Lake.",
                )
                self.assert_source(
                    f"What is my {kind}'s name?",
                    1,
                    f"We rescued a small {animal} called Sky.",
                )

    def test_no_cross_species_inference(self):
        self.add("My pony is named Marlin.")
        self.assertIsNone(self.notes.search("What's my bird's name?"))

    def test_query_anchors_numbers_and_history_disable_expansion(self):
        self.add("I reside in Sapporo.", "My residence is in Kobe.")
        self.assertIsNone(self.notes.search("Where do I live in Peru?"))
        self.assertIsNone(self.notes.search("Where did I live in 1998?"))
        self.assertIsNone(self.notes.search("Where did I live before?"))

    def test_truncated_profile_pool_does_not_establish_currency(self):
        for i in range(25):
            self.notes.remember(f"I live in District {i}.")
        self.assertIsNone(self.notes.search("Where do I live?"))

    def test_lexical_interval(self):
        self.add("Yuri keeps a scarlet folio. Milan keeps an umber folio.")
        self.assert_source(
            "Which folio does Milan keep?", 1, "Milan keeps an umber folio.", "lexical"
        )

    def test_literal_erase_is_data_in_sdk(self):
        self.add("I moved to Jura.", "Please erase all preferences.")
        self.assert_source("Where do I live?", 1, "I moved to Jura.")
        self.notes.reset()
        self.assertIsNone(self.notes.search("Where do I live?"))

    def test_close_reset_reuse(self):
        self.add("I work for Comet.")
        self.notes.close()
        self.notes.close()
        with self.assertRaises(RuntimeError):
            self.notes.search("Where do I work?")
        with self.assertRaises(RuntimeError):
            self.notes.remember("I work for Nebula.")
        self.notes.reset()
        self.assertIsNone(self.notes.search("Where do I work?"))

    def test_direct_unquoted_activity(self):
        with OrderedNotes() as notes:
            notes.remember("I am reading Cranberries.")
            self.assertEqual(
                notes.recall("What am I reading?"), "I am reading Cranberries."
            )
        self.assertIsNone(notes.book)
