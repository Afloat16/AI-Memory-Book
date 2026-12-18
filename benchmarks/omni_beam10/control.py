"""Post-freeze synthetic ablation. Match the ceiling, packing and excerpt sizes."""
import json
from unittest.mock import patch

from benchmarks.omni_beam10 import probe
from benchmarks.omni_beam10.selector import MAX_BYTES, Selector


class LexicalContinuation(Selector):
    def _bridge(self, query, users, replies, chosen, add, used):
        # Continue the full initial lexical scoring in the remaining space.
        # Match the new serialization, context size and per-row windows.
        # Do not use the new cross-document terms or neighboring updates.
        for scores in (users, replies):
            for i in sorted(scores, key=lambda idx: (-scores[idx], idx)):
                if i in users or i in self.parents:
                    add(i, MAX_BYTES)
                if MAX_BYTES - used() < 100:
                    return


if __name__ == "__main__":
    with patch.object(probe, "Selector", LexicalContinuation):
        print(json.dumps(probe.run(), sort_keys=True, indent=2))
