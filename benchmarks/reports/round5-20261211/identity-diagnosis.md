# Identity lookup: ordinary-prose rejection diagnosis

Status: **diagnosis only; no adapter changes, new retrieval tests, or new benchmark score.**

Recorded at 2026-12-11T08:14:24.533560+00:00. Inspected project base:
`e62b3014f606049ecd03352148d3f3440e8bfcf8`.

## Finding

The existing AMB identity adapter treats inferred subject names as a hard
retrieval condition. For the four ordinary-prose notes in the previously
published stress fixture, name extraction does not produce any of the six
requested names. The final filter therefore rejects those notes regardless
of whether the native search prefix contains them.

This explains a deterministic rejection mechanism. This diagnosis did **not**
rerun native retrieval or measure how many of those six sources were present
in the native prefix. It does not establish that removing the name filter
would satisfy the entire stress fixture.

The existing [Round 2 report](../amb-20261210/ROUND2.md) records identity
**24/30**, subject **16/30**, and ordinary prose **0/6** for both. The
[stress fixture](../amb-20261210/identity-development/identity-transfer.py)
explicitly says its author knew the algorithm and that it is neither blinded
nor official. Those remain the historical results; this document adds no score.

## Source-level path

The relevant path is
[`AIMemoryBookIdentityProvider.ingest`](../../amb_identity_provider.py)
through [`_tags` and `_subjects`](../../amb_tagged_provider.py), followed by
[`_lookup` and `retrieve`](../../amb_identity_provider.py).

1. `_tags(document)` infers names only when the caller did not provide an
   explicit `name:` tag. `_subjects(text)` unconditionally includes the first
   word as a tentative name. It may also add a short initial phrase before a
   recognized predicate. It is designed for subject-first notes and explicitly
   avoids promoting later mentions into subject names.
2. `_aliases(text)` handles a leading compound identifier and its short alias
   run. If the first key normalizes to fewer than two components, it returns
   `None`. All four relevant ordinary-prose notes take this path. The fallback
   [`_heading_names`](../../amb_subject_provider.py) does not recover the
   requested names from those sentences.
3. `_lookup(query, filters, tag_sets)` forms the eligible name vocabulary only
   within the caller's user, scope and state constraints. Requested exact names
   and permitted single-edit fuzzy names are resolved against that vocabulary.
4. When no name resolves, `_lookup` produces an effective clause equivalent to
   `narrow_any = [{"resolve": "exact", "tags": []}]`. The list of alternatives
   is nonempty, but its set of permitted names is empty. `_predicate` therefore
   rejects every document. The search text falls back to the original query,
   but the final name predicate does not fall back.
5. `retrieve` still calls the native provider and then applies this predicate
   to its original top-k prefix. It does not backfill excluded results. The
   8,192-character internal budget cannot repair a name that extraction omitted.

The native prefix's k and the hard identity condition are separate constraints.
The code deliberately protects a subject's identity from incidental mentions;
this is not a generic full-text-search contract.

## Exact six-case diagnosis

A read-only Python diagnostic imported the existing extraction and lookup
functions and inspected the existing fixture. It did not change any provider,
fixture or expected answer. These are the computed name tags on the relevant
notes and the resulting acceptance predicate:

| Existing request | Original note | Computed name tags | Final predicate |
|---|---|---|---|
| `wood lathe` | The volunteer assigned to the wood lathe is Jacinta. | `name:the` | false |
| `hand truck` | When the curtain falls, ask Nora to bring the hand truck. | `name:when` | false |
| `gloves` | Spare gloves are stored near the emergency ladder. | `name:spare`, `name:spare gloves` | false |
| `new guide` | The gallery's new guide is Lev. | `name:the` | false |
| `gallery` | The gallery's new guide is Lev. | `name:the` | false |
| `volunteer` | The volunteer assigned to the wood lathe is Jacinta. | `name:the` | false |

The relevant fixture notes have the requested user and scope and an inferred
current state. Their failure is already forced by the name predicate. For
`gloves`, the longer inferred phrase `spare gloves` does not match a one-word
request under the exact or same-word-count fuzzy rule.

Removing only the leading articles or adding a few omitted words would not
resolve the general contract. `wood lathe` and `hand truck` refer to objects
inside a sentence; they are not merely incorrectly tokenized leading subjects.

## Why an unconditional body fallback is not an established repair

The same historical stress fixture requires other body mentions to return no
source. Examples include:

| Request required to be negative | Existing source containing those words |
|---|---|
| `cutting bench` | fuse supplies the cutting bench. |
| `riverside building` | resin_workshop CobaltFin CF lacquer studio Uses the riverside building. |
| `monthly rehearsal` | Caldera (aka Ember) manages the monthly rehearsal. |

The fixture also protects numbered subjects from unqualified fragments and
relationship notes from being returned merely because the relationship target
is named. Converting every body n-gram into an identity alias, or dropping a
name filter whenever its vocabulary is empty, removes those protections.
Whether a native ranking would actually return each extra source was not
remeasured here; the concrete issue is that the fallback would make such
sources eligible under a contract that currently requires rejection.

The positive ordinary-prose object lookups and the negative body-mention
lookups therefore require an explicit account of retrieval intent. They cannot
be justified solely by detecting a literal word somewhere in a document.

## Bounded follow-up proposal, not implemented

A future general solution can make subject lookup and content lookup explicit
and retain the provenance of extracted identity tags:

- Subject lookup preserves hard caller-supplied name conditions, scope, user
  isolation, state restrictions, numbered subjects and relationship protection.
- Content lookup uses ordinary source-text matching only when the caller
  chooses that meaning; it keeps the same user/scope/state conditions and the
  same original top-k and source-budget semantics.
- Tag provenance distinguishes caller-supplied identities, structured heading
  aliases and weak first-word guesses. A weak guess such as `the` should not be
  presented as a reliable subject identity.

Before implementing that proposal, define independent paired examples in which
identical source text is queried under the two distinct intents. Include
relationship targets, incidental mentions, lifecycle exclusions and multiple
users/scopes. Freeze that contract first. The existing AMB suite can then be
used as exposed regression evidence. Changing a request's lookup semantics
must not be represented as an improvement on the original unchanged test.

No new interface, extractor, fallback, special-case list or test was introduced
in this round. In particular, this document is not approval to change an
existing `name:` filter into a body match.

## Native PrecisionMemBench is a separate execution path

The existing AMB **77/77** result is reported in the
[Round 2 report](../amb-20261210/ROUND2.md), including its active/structural/empty
breakdown. It must not be substituted for the native PrecisionMemBench result.

The native [`PrecisionMemStore.search`](../../precisionmem_service.py)
accepts `query`, `user_id`, optional `limit` and optional `scope`. It maps the
user/scope to the native store and calls `MemoryBook.recall` directly. It does
not invoke the AMB identity provider, `_lookup`, or the AMB `narrow_any` filter.
The native adapter's `add` path uses supplied text for indexing and opaque
belief IDs for source mapping. Its comments state that the official runner
already serializes names and aliases into that text.

The separate optional
[precision experimental transport](../../precisionmem_experimental_service.py)
uses `memory_book.precision_recall`, a lexical coverage selector; that is also
not this AMB identity filter. Improvements to the identity route therefore
need their own unchanged-contract evaluation and provide no direct evidence
of a better native PrecisionMemBench score or an accepted leaderboard rank.

## Inspected evidence identity

These hashes bind the existing files used for this diagnosis. Original
Round 2 files and adapters were left unchanged.

| File | SHA-256 |
|---|---|
| `benchmarks/amb_identity_provider.py` | `350ecb54dcc578b70f95cbeeb18a621ccb360cbdb2421b41b7db9d1845425465` |
| `benchmarks/amb_tagged_provider.py` | `6324429e0ea2bf89dec1ed3d27f032dd9b34c4d3f5373c4442863d930a593b45` |
| `benchmarks/amb_subject_provider.py` | `de4e532a46880557417707ca0e463ff453eef3c286c3c940c56f38afc3e1e501` |
| `benchmarks/precisionmem_service.py` | `667ad0851a83196578e62fad3de80da071565f6c49834a73b97995cd7f217307` |
| `benchmarks/reports/amb-20261210/identity-development/identity-transfer.py` | `c06cd53083e0a4f492c4b87b115ccbf6af2b5e96a77134bbb2b5c5859b5a6082` |
| `benchmarks/reports/amb-20261210/identity-development/identity-transfer.json` | `2a3d04a59aeedc33d963b2e314ab995c916d442861a42755388c727e6b7ca0c4` |
