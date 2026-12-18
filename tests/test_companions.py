"""Independent, local checks with invented names, dates and actions."""
import unittest
from memory_book.companions import companions


PEOPLE = {"Jo": "c1", "Joanna": "c1", "Fatima": "c2", "Iñaki": "c3", "O'Neil": "c4"}


def session(day, text, speaker="u", role="user"):
    return {"date": day, "turns": [{"role": role, "speaker": speaker, "content": text}]}


def count(records, aliases=PEOPLE, **kwargs):
    return companions(records, "u", "played chess", "play chess",
                      aliases, as_of="2028-03-02", **kwargs)


class PeopleTests(unittest.TestCase):
    def test_repeated_named_day_and_people(self):
        result = count([
            session("2028-02-29", "I played chess with Jo today."),
            session("2028-03-01", "Yesterday, Joanna and I played chess."),
            session("2028-03-02", "I played chess with Jo and Fatima yesterday."),
            session("2028-03-02", "Jo, Fatima, and I played chess today."),
        ])
        self.assertEqual(result.count, 2)
        self.assertEqual(result.person_days, (("2028-02-29", "c1"), ("2028-03-01", "c1"),
                                             ("2028-03-01", "c2"), ("2028-03-02", "c1"),
                                             ("2028-03-02", "c2")))
        self.assertEqual(len(result.citations), 6)

    def test_other_user_assistant_and_missing_scope(self):
        content = "I played chess with Iñaki today."
        rows = [session("2028-02-29", content, "neighbor"),
                session("2028-02-29", content, role="assistant"),
                session("2028-02-29", content, None)]
        del rows[-1]["turns"][0]["speaker"]
        self.assertIsNone(count(rows).count)
        self.assertEqual(count(rows).citations, ())
        self.assertEqual(count(rows + [session("2028-03-01", "I played chess with Jo today.")]).people,
                         ("c1",))

    def test_aliases_and_unicode_source_spans(self):
        report = "I played chess with In\u0303aki and O’Neil on February 29, 2028."
        body = "🎲 Some context.   " + report + " A note."
        result = count([session("2028-03-02", body)])
        self.assertEqual(result.count, 2)
        self.assertEqual(result.people, ("c3", "c4"))
        for ref in result.citations:
            self.assertEqual(body[ref.start:ref.end], report)
            self.assertEqual(ref.day, "2028-02-29")

    def test_directional_correction_and_independent_partner(self):
        rows = [session("2028-03-01", "I played chess with Fatima and Jo today."),
                session("2028-03-02", "Correction: I did not play chess with Joanna yesterday.")]
        for seq in [rows, rows[::-1]]:
            result = count(seq)
            self.assertEqual(result.count, 1)
            self.assertEqual(result.people, ("c2",))
            self.assertEqual(sorted(r.status for r in result.citations),
                             ["confirmed", "denied", "superseded"])

    def test_conflict_is_unresolved_if_no_later_source_day(self):
        rows = [session("2028-03-01", "I played chess with Fatima and Jo today."),
                session("2028-03-01", "Correction: I didn't play chess with Jo today.")]
        result = count(rows)
        self.assertEqual(result.people, ("c2",))
        self.assertIsNone(result.count)
        self.assertEqual(sum(r.status == "conflict" for r in result.citations), 2)

    def test_negative_group_does_not_invalidate_individuals(self):
        rows = [session("2028-03-01", "I played chess with Jo today."),
                session("2028-03-02", "I didn't play chess with Jo and Fatima yesterday.")]
        result = count(rows)
        self.assertIsNone(result.count)
        self.assertEqual(result.people, ("c1",))

    def test_anonymous_or_unverified_names(self):
        for name in ("Ray", "someone", "Jo and Ray", "Me", "Jo and I", "him"):
            rows = [session("2028-03-02", f"I played chess with {name} today.")]
            self.assertIsNone(count(rows).count)
        self.assertIsNone(count([session("2028-03-02", "I played chess with Jo today.")],
                                aliases={"Jo": "u"}).count)

    def test_date_bounds_and_source_day(self):
        rows = [session("2028-03-01", "I played chess with Iñaki yesterday."),
                session("2028-03-02T03:00:00+11:00", "On 2028-03-01, I played chess with Fatima."),
                session("2028-03-03", "I played chess with O'Neil two days ago."),
                session("2028-03-01", "I played chess with Jo tomorrow.")]
        result = count(rows, since="2028-03-01")
        self.assertEqual(result.person_days, (("2028-03-01", "c2"),))

    def test_no_counterfactual_quoted_or_speculative_evidence(self):
        for sentence in ('"I played chess with Jo today."', "> I played chess with Jo today.",
                         "If I played chess with Jo today I would win.", "I played chess with Jo today?",
                         "I want to play chess with Jo today.", "I didn't play chess with Jo today.",
                         "I played chess with Jo last year.", "I played chess with Jo on 2028-02-30.",
                         "I played chess with Jo yesterday or today.", "I played chess with Jo."):
            self.assertIsNone(count([session("2028-03-02", sentence)]).count, sentence)

    def test_reject_bad_ids_and_parameters(self):
        for aliases in ({"Jo": "one", "jo": "two"}, {}, {"Jo and Ray": "x"},
                        {"Jo": " "}, {"us": "group"}):
            with self.assertRaises(ValueError):
                count([], aliases=aliases)
        with self.assertRaises(ValueError):
            count([], since="2028-03-04")
        with self.assertRaises(ValueError):
            companions([], "u", ".*", "play", PEOPLE, as_of="2028-03-01")
        with self.assertRaises(ValueError):
            companions([], "", "played", "play", PEOPLE, as_of="2028-03-01")


    def test_declared_synonyms_and_introductory_phrases(self):
        options = dict(equivalents=[("played a match", "play a match")],
                       introductions=["met", "caught up with"])
        rows = [session("2028-02-29", "Today I met Fatima and Jo, and we played a match."),
                session("2028-03-01", "I caught up with Joanna and we played chess today."),
                session("2028-03-02", "Correction: I did not play a match with Fatima two days ago.")]
        result = count(rows[::-1], **options)
        self.assertEqual(result.count, 1)
        self.assertEqual(result.person_days, (("2028-02-29", "c1"), ("2028-03-01", "c1")))

    def test_unresolved_compound_suppresses_partial_count(self):
        rows = [session("2028-03-01", "I played chess with Joanna today.")]
        for head in ("I met", "I called Jo about Fatima", "I met Jo or Fatima",
                     "I met Jo and three others", "I met someone", "I met 2",
                     "I thought about Jo", "I nearly met Fatima"):
            text = head + " and we played chess today."
            result = count(rows + [session("2028-03-01", text)], introductions=["met"])
            self.assertIsNone(result.count, head)
            self.assertEqual(result.people, ("c1",))
        self.assertIsNone(count(rows + [session("2028-03-01",
            "I met Fatima and we played chess today.")]).count)

    def test_no_implicit_verb_or_false_positive(self):
        options = dict(introductions=["met"])
        for text in ("I met Jo and we played chess tomorrow.",
                     "I met Jo and we played checkers today.",
                     "I met Jo and we might play chess today.",
                     "I met Jo and we played chess today?",
                     "I met Jo and we did not play chess today.",
                     "Jo and I didn't play chess today.",
                     "I played a match with Jo today.",
                     "I met Fatima and we played chess today, allegedly."):
            report = count([session("2028-03-01", text)], **options)
            self.assertEqual(report.people, (), text)
            self.assertIsNone(report.count)

    def test_conflicting_literal_parses(self):
        row = session("2028-03-01", "I met with Jo and we played chess today.")
        for phrases in (["met", "met with"], ["met with", "met"]):
            report = count([row], introductions=phrases)
            self.assertEqual(report.citations[0].status, "unresolved")
            self.assertIsNone(report.count)

    def test_invalid_name_number_and_phrase_configuration(self):
        for alias in ["Jo or Ray", "12", "2 others", "Jo & Ray", "Jo²"]:
            with self.assertRaises(ValueError):
                count([], aliases={alias: "id"})
        for params in (dict(equivalents=["ab"]), dict(introductions="met"),
                       dict(introductions=["never met"]), dict(introductions=["m.*"]),
                       dict(equivalents=[("did not play", "play")])):
            with self.assertRaises(ValueError):
                count([], **params)


if __name__ == "__main__":
    unittest.main()
