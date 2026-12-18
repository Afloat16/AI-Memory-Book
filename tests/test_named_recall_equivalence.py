"""Contract probes for the single-word and overlapping phrase matchers."""
from itertools import product
import unittest

from memory_book.named_recall import _matches


def near(a, b):
    if min(len(a), len(b)) < 4 or not (a.isalpha() and b.isalpha()):
        return False
    if len(a) > len(b):
        a, b = b, a
    if len(a) != len(b):
        return any(a == b[:j] + b[j + 1:] for j in range(len(b)))
    return any(a == b[:j] + b[j + 1] + b[j] + b[j + 2:] for j in range(len(b) - 1))


def oracle(phrase, query):
    for i in range(len(query) + 1 - len(phrase)):
        mismatches = [(a, b) for a, b in zip(phrase, query[i:]) if a != b]
        if not mismatches or len(mismatches) == 1 and near(*mismatches[0]):
            yield i, i + len(phrase), not mismatches


class NameMatcherContract(unittest.TestCase):
    def test_edited_word_boundaries(self):
        words = ("alpha", "lpha", "alph", "aplha", "alhpa", "alphs", "alpa", "alpha2",
                 "alp", "alphas", "αλφα", "αλφφα", "αφλα", "你好再见", "你再好见")
        for word in words:
            self.assertEqual(list(_matches((word,), words)), list(oracle((word,), words)))

    def test_overlaps_and_multiple_differences(self):
        words = ("sprig", "sprig", "sprig", "spri", "spirg", "sprig", "sap", "4elm", "4lem")
        for n in (1, 2, 3):
            for phrase in product(sorted(set(words)), repeat=n):
                self.assertEqual(list(_matches(phrase, words)), list(oracle(phrase, words)))
        self.assertEqual(list(_matches(words, words[:-1])), [])
