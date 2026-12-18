"""Equal-budget synthetic control. Never reads the public split."""
from unittest.mock import patch
import json

import probe
from selector import FIRST_BYTES, MAX_BYTES, Selector, _REPLY


class VolumeOnly(Selector):
    """Spend the same allowance, continuing the original ranked lists."""

    compact = False

    def _expand(self, query, users, replies, chosen, add, used):
        ratio = 0.64 if _REPLY.search(query) else 0.84
        reserve = FIRST_BYTES + int((MAX_BYTES - FIRST_BYTES) * ratio)
        for pool, limit in ((users, reserve), (replies, MAX_BYTES), (users, MAX_BYTES)):
            for i in sorted(pool, key=lambda j: (-pool[j], -j)):
                add(i, limit)
                if limit - used() < 100:
                    break


if __name__ == "__main__":
    with patch.object(probe, "Selector", VolumeOnly):
        data = probe.run()
    for group in data["result"].values():
        group["volume_only"] = group.pop("extended")
    for key in ("digest", "size", "excerpts"):
        data[key]["volume_only"] = data[key].pop("extended")
    print(json.dumps(data, indent=2, sort_keys=True))
