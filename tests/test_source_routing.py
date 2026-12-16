"""Synthetic heading controls independent of any published benchmark."""

import unittest

from memory_book.source_routing import HeadingIndex


class HeadingTests(unittest.TestCase):
    def test_high_coverage_title_overrides_short_acronym_match(self):
        index = HeadingIndex(
            ["BT Summary", "Blue Transit Operations Policy for North Valley"]
        )
        picked = index.prefer("Blue Transit Operations Policy for North Valley", 0)
        self.assertEqual((picked.index, picked.reason), (1, "stronger_heading"))
        self.assertNotIn("Transit", repr(picked))

    def test_numbered_revision_overcomes_incidental_number(self):
        index = HeadingIndex(
            [
                "Cedar Handbook Edition 2 District Office page 9",
                "Cedar Handbook Edition 9 District Office",
            ]
        )
        picked = index.prefer("Cedar Handbook Edition 9 District Office", 0)
        self.assertEqual((picked.index, picked.reason), (1, "numbered_phrase"))

    def test_missing_required_number_rejects_stronger_match(self):
        index = HeadingIndex(
            ["Review 6", "District Office Annual Review of Maintenance Edition 5"]
        )
        self.assertEqual(
            index.prefer(
                "District Office Annual Review of Maintenance Edition 6", 0
            ).index,
            0,
        )

    def test_tied_candidates_do_not_depend_on_order(self):
        title = "Marine navigation safety inspection plan"
        first, second = "First appendix " + title, "Second appendix " + title
        for pair in [(first, second), (second, first)]:
            index = HeadingIndex(["Review", *pair])
            self.assertEqual(index.prefer(title, 0).index, 0)

    def test_terms_without_adjacent_pairs_are_insufficient(self):
        index = HeadingIndex(["Map", "water sewer road rail"])
        self.assertEqual(index.prefer("rail road sewer water", 0).index, 0)

    def test_short_composite_title_and_repeated_words_preserve_fallback(self):
        index = HeadingIndex(["Records", "Data transit guide"])
        for title in [
            "",
            "Data transit guide",
            "Data transit guide guide data transit",
            "x" * 1100,
        ]:
            self.assertEqual(index.prefer(title, 0).index, 0)

    def test_canonical_unicode_equivalence(self):
        index = HeadingIndex(["Guide", "École – réseau de recherche technique"])
        self.assertEqual(
            index.prefer("E\u0301COLE réseau de recherche technique", 0).index, 1
        )

    def test_heading_boundary_and_separate_scopes(self):
        title = "Summit Construction Materials Price List"
        a = HeadingIndex(["Other", " " * 4096 + title])
        b = HeadingIndex(x for x in ("Other", title))
        self.assertEqual(b.prefer(title, 0).index, 1)
        self.assertEqual(a.prefer(title, 0).index, 0)

    def test_input_validation(self):
        with self.assertRaises(TypeError):
            HeadingIndex("string")
        with self.assertRaises(TypeError):
            HeadingIndex([None])
        with self.assertRaises(TypeError):
            HeadingIndex(["heading"]).prefer(None, 0)
        for fallback in [-1, 1, True, 0.0]:
            with self.assertRaises(ValueError):
                HeadingIndex(["heading"]).prefer("some document", fallback)
