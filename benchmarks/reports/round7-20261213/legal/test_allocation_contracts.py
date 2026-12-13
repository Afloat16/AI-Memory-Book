"""Synthetic source/budget contracts; no benchmark data is loaded."""
import json
from pathlib import Path
import allocation_candidate as candidate
from benchmarks import amb_sections_v2_provider as previous
from memory_book.token_budget import TokenCounter


def main():
    counter = TokenCounter("cl100k_base")
    text = "\n\n".join(f"Section {i}.1 Records and inspection. Clause {i} requires keeping independent audit records. "
                         + ("Operations continue under the ordinary contract. " * 24) for i in range(1, 35))
    index = previous._index(text, counter)
    outcomes = []
    for policy in candidate.POLICIES:
        def run(t, ix, q, k, budget):
            spans = candidate.windows(t, ix, q, k, budget, counter, policy=policy)
            assert len(spans) <= k
            assert all(type(a) is int and type(b) is int and 0 <= a < b <= len(t) for a, b in spans)
            ordered = sorted(spans)
            assert all(b <= c for (_, b), (c, _) in zip(ordered, ordered[1:]))
            assert counter.count("\n\n".join(t[a:b] for a, b in spans)) <= budget
            return spans
        expected = run(text, index, "Which audit records may be inspected?", 5, 4096)
        assert len(expected) == 5
        outcomes.append({"policy": policy, "contract": "five_disjoint_original_slices_with_joined_budget", "passed": True})
        assert run(text, index, "audit", 0, 4096) == []
        assert run(text, index, "audit", 5, 0) == []
        outcomes.append({"policy": policy, "contract": "zero_limits", "passed": True})
        short = "Records shall be retained."
        assert run(short, previous._index(short, counter), "audit", 5, 4096) == [(0, len(short))]
        outcomes.append({"policy": policy, "contract": "short_source_exact_preservation", "passed": True})
        run(text, index, "What operations may continue?", 5, 4096)
        assert run(text, index, "Which audit records may be inspected?", 5, 4096) == expected
        outcomes.append({"policy": policy, "contract": "query_history_independence", "passed": True})
        unicode_text = "记录与审计。 " * 80 + "Contract records and inspection. " * 100
        unicode_index = previous._index(unicode_text, counter)
        for budget in (1, 7, 31):
            run(unicode_text, unicode_index, "records", 5, budget)
        outcomes.append({"policy": policy, "contract": "tiny_unicode_budget_and_original_coordinates", "passed": True})
        for k, budget in ((-1, 10), (1, -10)):
            try:
                candidate.windows(text, index, "audit", k, budget, counter, policy=policy)
            except ValueError:
                pass
            else:
                raise AssertionError("Invalid limits accepted")
        outcomes.append({"policy": policy, "contract": "negative_limits_rejected", "passed": True})
    try:
        candidate.windows(text, index, "audit", 5, 4096, counter, policy="undeclared")
    except ValueError:
        pass
    else:
        raise AssertionError("Undeclared policy accepted")
    outcomes.append({"policy": None, "contract": "undeclared_policy_rejected", "passed": True})
    print(json.dumps({"contracts": outcomes, "passed": len(outcomes), "model_inference_calls": 0}, indent=2))


if __name__ == "__main__":
    main()
