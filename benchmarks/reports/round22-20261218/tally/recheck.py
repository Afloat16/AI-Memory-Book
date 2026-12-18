"""Rerun the now-known cases with the integrated package, offline."""
import json
import sys

from memory_book import activity_tally

sys.modules['activity_tally'] = activity_tally
import challenge
import compare

if __name__ == "__main__":
    for suite in (compare.compare(), challenge.run()):
        print(json.dumps(suite["counts"], sort_keys=True))
