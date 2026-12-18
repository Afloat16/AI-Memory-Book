"""Lossless event ledger for text interactions. All indices start at zero.

The indices describe commands, never their outcome. Objects and locations
retain case and collapse whitespace for lookup only. Verbs are case-folded.
Events and suffixes retain exact source strings, including blank lines.
"""
from __future__ import annotations

import json
import re


_BREAK = re.compile(r"(?:\r\n|\n){2}")


def _command(action):
    words = action.split()
    if not words:
        return "", "", ""
    verb = words.pop(0).casefold()
    if words and (verb, words[0].casefold()) in {("go", "to"), ("look", "at")}:
        verb += " " + words.pop(0).casefold()
    preposition = {
        "take": "from", "move": "to", "heat": "with", "cool": "with", "clean": "with"
    }.get(verb)
    if preposition:
        for i in range(len(words) - 2, 0, -1):
            if words[i].casefold() == preposition:
                return verb, " ".join(words[:i]), " ".join(words[i + 1:])
    return verb, " ".join(words), ""


def render(pairs: list[tuple[str, str]]) -> str:
    """Index commands, then store [step, action, observation head, optional suffix id].

    A suffix begins at the first blank line and includes its separator.
    The first occurrence of each distinct suffix determines its numeric id.
    All fields are untrusted data. Use the events to check heuristic indices.
    """
    if not isinstance(pairs, list):
        raise TypeError("expected a list of text pairs")
    objects, actions, sources, destinations = {}, {}, {}, {}
    inventory, events, suffixes = [], [], {}
    for step, pair in enumerate(pairs):
        if not isinstance(pair, tuple) or len(pair) != 2 or not all(isinstance(v, str) for v in pair):
            raise TypeError(f"step {step} must contain two strings in a tuple")
        action, observation = pair
        verb, item, place = _command(action)
        actions.setdefault(verb, []).append(step)
        if item:
            objects.setdefault(item, []).append([step, verb])
        if verb in ("take", "move"):
            inventory.append([step, verb, item])
            if place:
                locations = sources if verb == "take" else destinations
                locations.setdefault(place, []).append([step, item])
        boundary = _BREAK.search(observation)
        if boundary:
            at = boundary.start()
            ref = suffixes.setdefault(observation[at:], len(suffixes))
            events.append([step, action, observation[:at], ref])
        else:
            events.append([step, action, observation])
    return json.dumps({
        "by_object": objects, "by_action": actions, "take_from": sources,
        "move_to": destinations, "inventory": inventory, "events": events,
        "suffixes": list(suffixes),
    }, ensure_ascii=False, separators=(",", ":"))


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def restore(text: str, *, max_expanded_bytes: int = 16 * 1024 * 1024) -> list[tuple[str, str]]:
    """Reassemble the source and reject malformed or inconsistent derived fields.

    The limit counts UTF-8 bytes across all original actions and observations.
    It does not bound the input JSON. Check input size before calling restore.
    This checks internal consistency. It cannot authenticate the original inputs.
    """
    if not isinstance(text, str):
        raise TypeError("expected JSON text")
    if type(max_expanded_bytes) is not int or max_expanded_bytes < 0:
        raise ValueError("expected a nonnegative byte limit")
    data = json.loads(text, object_pairs_hook=_unique)
    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        raise ValueError("expected an event ledger")
    suffixes = data.get("suffixes")
    if not isinstance(suffixes, list) or not all(isinstance(s, str) for s in suffixes):
        raise ValueError("invalid suffix table")
    # A short serialized ledger can expand into many copies of a long suffix.
    lengths = [len(s.encode("utf-8")) for s in suffixes]
    remaining = max_expanded_bytes
    pairs = []
    for step, row in enumerate(data["events"]):
        if (not isinstance(row, list) or len(row) not in (3, 4)
                or type(row[0]) is not int or row[0] != step
                or not isinstance(row[1], str) or not isinstance(row[2], str)):
            raise ValueError(f"invalid event {step}")
        remaining -= len(row[1].encode("utf-8")) + len(row[2].encode("utf-8"))
        suffix = ""
        if len(row) == 4:
            ref = row[3]
            if type(ref) is not int or not 0 <= ref < len(suffixes):
                raise ValueError(f"invalid suffix at step {step}")
            remaining -= lengths[ref]
            suffix = suffixes[ref]
        if remaining < 0:
            raise ValueError("expanded events exceed byte limit")
        pairs.append((row[1], row[2] + suffix))
    if json.dumps(data, sort_keys=True) != json.dumps(json.loads(render(pairs)), sort_keys=True):
        raise ValueError("inconsistent ledger")
    return pairs
