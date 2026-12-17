"""Disposable notes from one authenticated speaker, in delivery order.

No command execution, wall-clock inference, persistent archive or answer
generation. The optional English profile grammar returns only original excerpts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .anchored_recall import anchors
from .store import MemoryBook
from .text import query_terms


@dataclass(frozen=True)
class NoteMatch:
    """Exact character offsets in the selected user message, end exclusive."""

    text: str
    session_id: str
    start: int
    end: int
    reason: str


_UPDATE = re.compile(
    r"\b(?:update[ds]?|changed?|correct(?:ed|ion)|instead|now|moved|"
    r"replac(?:es?|ed|ing)|no longer|new|revised|supersedes?)\b",
    re.IGNORECASE,
)
_GENERIC = {
    "user",
    "currently",
    "have",
    "has",
    "had",
    "their",
    "he",
    "she",
    "his",
    "her",
    "they",
    "much",
    "many",
}
_SENTENCES = re.compile(r"(?<=[.!?])\s+")


def _coverage(terms, words):
    """Count common English inflections but keep identifiers literal."""
    matched = terms & words
    for term in terms - matched:
        if (
            len(term) >= 4
            and term.isascii()
            and term.isalpha()
            and (term + "s" in words or (term.endswith("ing") and term[:-3] in words))
        ):
            matched.add(term)
    return matched


def _focus(text, terms):
    """Narrow parallel statements only when one sentence contains all matches."""
    sentences = _SENTENCES.split(text)
    matched = _coverage(terms, set(query_terms(text)))
    if len(sentences) < 2 or not matched:
        return text
    # Prefer one parallel statement with a distinguishing term. Leave
    # key/value lists and repeated exact subjects together for context.
    parts = [set(query_terms(s)) for s in sentences]
    matches = [_coverage(terms, words) for words in parts]
    if matches.count(matched) == 1 and ":" not in text:
        i = matches.index(matched)
        if any(parts[i] & other for j, other in enumerate(parts) if j != i):
            return sentences[i]
        if sum(s.lower().startswith(("my ", "i ")) for s in sentences) > 1:
            return sentences[i]
    return text


# Concepts are retrieval cues only. No expansion text is written to memory
# or returned to the caller. Named entities and numeric constraints always
# use literal matching. Restrict expansion to first-person, single-slot queries.
_PERSON = re.compile(r"\b(?:I|my|our|we|the user)\b", re.IGNORECASE)
_PAST = re.compile(
    r"\b(?:did|was|were|used to|formerly|previous\w*|before|ago|history|original\w*)\b",
    re.IGNORECASE,
)
_PLACE = {"live", "living", "reside", "residence", "home", "based", "city", "town"}
_WORK = {
    "work",
    "employer",
    "employs",
    "working",
    "job",
    "company",
    "organization",
    "employed",
}
_MEDIA = {
    "reading": {"reading", "read", "book", "novel", "audiobook"},
    "watching": {"watching", "watch", "movie", "film", "show", "series"},
    "playing": {"playing", "play", "game", "videogame"},
    "listening": {"listening", "listen", "podcast", "album", "song"},
}
_NAMES = {
    "dog": ("dog", "puppy", "pup", "canine"),
    "cat": ("cat", "kitten", "kitty", "feline"),
    "horse": ("horse", "foal", "pony", "mare", "stallion"),
    "rabbit": ("rabbit", "bunny"),
    "bird": ("bird", "parrot", "parakeet", "canary"),
}


def _intent(query, terms):
    terms = terms - {"am"}
    if not _PERSON.search(query) or not terms or _PAST.search(query):
        return None
    if terms <= _PLACE and re.search(
        r"\b(?:where|residence|home|city|town)\b", query, re.IGNORECASE
    ):
        return (
            "location",
            "live living reside based moved relocated settled home left residing",
        )
    if terms <= _WORK and re.search(
        r"\b(?:where|employer|company|organization|employs)\b", query, re.IGNORECASE
    ):
        return (
            "employment",
            "work working employed employer accepted job position started quit left",
        )
    for activity, cues in _MEDIA.items():
        if activity in terms and terms <= cues:
            return activity, f"{activity} started began finished completed"
    for kind, aliases in _NAMES.items():
        if "name" in terms and terms - {"name"} == {kind}:
            return kind, " ".join((*aliases, "named", "called"))
    return None


# A first-person predicate at the start of an independent sentence keeps
# hypothetical plans, invitations, third-party notes and most quotes out.
_ACTOR = r"(?:i|we)(?:['’](?:ve|m|re)| (?:am|are|have))?"
_PREFIX = rf"^(?:(?:but|and|now|actually|update)[,:]? )?{_ACTOR} (?:(?:just|now|currently|officially|finally|all|recently) ){{0,3}}"
_LOCATION = re.compile(
    rf"(?:{_PREFIX}(?:(?:live|living|reside|residing|based|settled) in|(?:moved|relocated) to)|"
    r"(?:my|our) (?:home|residence) is in) [\w-]+",
    re.IGNORECASE,
)
_EMPLOYER = re.compile(
    rf"(?:{_PREFIX}(?:(?:work|working|employed)(?: as [\w -]{{1,60}}?)? (?:at|for|with|by))|"
    r"(?:my|our) employer is) [\w-]+",
    re.IGNORECASE,
)
_ROLE = re.compile(
    rf"{_PREFIX}accepted (?:a |an |the )?(?:[\w-]+ ){{0,5}}(?:job|role|position) (?:at|with) (.+)",
    re.IGNORECASE,
)
_START = re.compile(rf"{_PREFIX}started (?:at|with) (.+)", re.IGNORECASE)
_TITLE = r"""["'“‘]([^"'”’]{1,120})["'”’]"""
_NEW_TITLE = re.compile(
    rf"^(?:{_PREFIX}|(?:just |now )?)(?:started|began) {_TITLE}", re.IGNORECASE
)
_END = re.compile(rf"^(?:{_PREFIX})?(?:finished|completed) (.+)", re.IGNORECASE)
_DELAY = re.compile(
    r"\b(?:next|tomorrow|soon|maybe|might|may|plan|will|if|would|unless|not|never|hoping|considering)\b",
    re.IGNORECASE,
)


def _organization(value):
    return (
        re.split(
            r"\s+(?:as|in|now|today|this|on|last|for)\s*\b",
            value,
            1,
            flags=re.IGNORECASE,
        )[0]
        .rstrip(".,!")
        .casefold()
    )


def _transition(kind, sentences):
    """Return (source, sentence) for the latest supported declaration."""
    current = pending = title = None
    for record, sentence in sentences:
        if kind in _MEDIA:
            inherit = pending == record
            pending = None
        if "?" in sentence or _DELAY.search(sentence):
            continue
        if kind == "employment":
            offer = _ROLE.match(re.sub(r"^[\w ]{1,32} [—–-] ", "", sentence))
            start = _START.match(sentence)
            if offer:
                pending = _organization(offer[1])
                continue
            if re.match(
                rf"{_PREFIX}(?:(?:quit|left) (?:my |our )?job|no longer (?:work|employed|working))\b",
                sentence,
                re.IGNORECASE,
            ):
                current = None
            if _EMPLOYER.match(sentence) or (
                start and pending and _organization(start[1]) == pending
            ):
                current = record, sentence
                pending = None
        elif kind == "location":
            if re.match(
                rf"{_PREFIX}no longer (?:live|reside|based|living|residing) in ",
                sentence,
                re.IGNORECASE,
            ):
                current = None
            if _LOCATION.match(sentence):
                current = record, sentence
        elif kind in _NAMES:
            words = "|".join(_NAMES[kind])
            if re.match(
                rf"(?:{_PREFIX}(?:got|adopted|rescued|bought|have|own) (?:[\w-]+ ){{0,5}}|(?:my|our) (?:new |old )?)"
                rf"(?:{words})\b(?:[’']s | (?:is )?| [—–-] (?:[\w-]+ ){{1,4}})(?:named|called|name is) [\w-]+",
                sentence,
                re.IGNORECASE,
            ):
                current = record, sentence
        else:
            action = re.match(
                rf"{_PREFIX}{kind} (?:to )?(?:{_TITLE}|[\w-]+)", sentence, re.IGNORECASE
            )
            completed = _END.match(sentence)
            started = _NEW_TITLE.match(sentence)
            if action:
                title = action[1].casefold() if action[1] else None
                current = record, sentence
            elif (
                completed
                and title
                and re.search(
                    r"(?<!\w)" + re.escape(title) + r"(?!\w)", completed[1].casefold()
                )
            ):
                current = title = None
                pending = record
            elif started and inherit:
                # Inherit a medium only across an explicit completion in
                # this very turn that names the prior work. No bare starts.
                title = started[1].casefold()
                current = record, sentence
    return current


class OrderedNotes:
    """One disposable, single-threaded note stream in caller-supplied order.

    The caller authenticates the writer. A stored note never acts as a command.
    Reset or close discards all notes and source IDs in this instance.
    """

    def __init__(self):
        self.book = None
        self.reset()

    def __enter__(self):
        self._open()
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if self.book is not None:
            self.book.close()
            self.book = None

    def reset(self):
        self.close()
        self.book = MemoryBook(":memory:", segmentation="session", cache_size=0)
        self.sequence = 0

    def _open(self):
        if self.book is None:
            raise RuntimeError("notes are closed")
        return self.book

    def remember(self, text: str) -> str:
        """Store one direct statement. Return its session ID in this stream."""
        book = self._open()
        sequence = self.sequence + 1
        session = str(sequence)
        book.ingest(
            {
                "project": "notes",
                "session_id": session,
                "messages": [{"role": "user", "content": text}],
            }
        )
        self.sequence = sequence
        return session

    def _match(self, session, text, reason):
        raw = self._open().get_session("notes", str(session))["messages"][0]["content"]
        start = raw.rfind(text) if reason == "profile" else raw.find(text)
        if start < 0 or not text:
            return None
        return NoteMatch(text, str(session), start, start + len(text), reason)

    def _profile(self, kind, cues):
        related = self._open().recall(
            cues,
            project="notes",
            use_cache=False,
            temporal="relevance",
            limit=20,
            budget_chars=16000,
        )
        # A clipped pool may omit a later qualifying correction.
        if related["truncated"]:
            return None
        statements = []
        for hit in related["results"]:
            if hit["truncated"] or len(hit["source_refs"]) != 1:
                return None
            session = int(hit["source_refs"][0]["session_id"])
            text = hit["text"].removeprefix("USER: ")
            if "\n" in text or len(text) > 800:
                return None
            statements.extend(
                (session, sentence) for sentence in _SENTENCES.split(text)
            )
        latest = _transition(kind, sorted(statements, key=lambda pair: pair[0]))
        return self._match(*latest, "profile") if latest else None

    def search(self, query: str) -> NoteMatch | None:
        """Return one exact excerpt, or None when no supported note is found."""
        native = self._open().recall(
            query, project="notes", use_cache=False, temporal="relevance"
        )
        updates = not native["temporal"].get("historical_cues")
        terms = set(query_terms(query)) - _GENERIC
        required = set(anchors(query)) | {t for t in terms if t.isdigit()}
        if updates and not required:
            intent = _intent(query, terms)
            if intent:
                return self._profile(*intent)
        selected = None
        for hit in native["results"]:
            text = hit["text"].removeprefix("USER: ")
            words = set(query_terms(text))
            covered = _coverage(terms, words)
            if not covered or not required <= words:
                continue
            if not required and len(covered) * 2 < len(terms):
                continue
            sequence = int(hit["source_refs"][0]["session_id"])
            if selected is None or (
                updates
                and sequence > selected[0]
                and _UPDATE.search(text)
                and covered & selected[1]
            ):
                selected = sequence, covered, text
        if selected is None:
            return None
        return self._match(selected[0], _focus(selected[2], terms), "lexical")

    def recall(self, query: str) -> str:
        hit = self.search(query)
        return hit.text if hit else "I don't know."
