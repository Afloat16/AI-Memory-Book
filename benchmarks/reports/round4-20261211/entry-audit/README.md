# AML and LongMemEval-V2 entry audit — 11 December 2026

Checked at **13:17 China time** (05:17 UTC), using the benchmark owners'
current repositories, websites and linked form. This was a bounded read-only
check: no registration, deployment, evaluation, model spending or message.
[Machine-readable evidence](audit.json) records URLs, current commits,
retrieval limits and the public form response hash.

| Route | Current submission opportunity | Immediate blocker |
|---|---|---|
| AML | No reopened admission/new cycle found in the current official announcements. | Confirmed admission window, public Add/Search deployment and an approved Eval Key. |
| LongMemEval-V2 | Official package route remains advertised; its public form returns HTTP 200 with an initial form page. | Complete required reader/judge evaluation of both domains, followed by validated packaging and review. |

## AML: no confirmed new admission since 8 December

The live official repository head is
[`44c725793fec72b9c9e90a1e85cc1093377d39c8`](https://github.com/AML-memory/agent-memory-leaderboard/commit/44c725793fec72b9c9e90a1e85cc1093377d39c8),
dated 27 November. Its [README](https://github.com/AML-memory/agent-memory-leaderboard/blob/44c725793fec72b9c9e90a1e85cc1093377d39c8/README.md)
still records Cycle 2: materials closed 31 October, the portal closed
1 November at 02:00 China time, formal evaluation ended 4 November at
23:59, and final results were released 19 November.

The [official results announcement](https://agentmemoryleaderboard.ai/blog?post=phase2-results-20261119)
says the centralized evaluation has ended and directs teams to prepare for
future arrangements. No later reopening/new-cycle notice was found in the
bounded official-source check. This supports **no confirmed opening**, without
claiming access to private admission decisions. Direct GETs of
[evaluation](https://agentmemoryleaderboard.ai/evaluation),
[rules](https://agentmemoryleaderboard.ai/rules) and
[API guide](https://agentmemoryleaderboard.ai/api-guide) timed out in this
environment; no authenticated portal was inspected.

The [official participation FAQ](https://agentmemoryleaderboard.ai/competition/)
clarifies a useful future route. Academic entries prescribe
`text-embedding-v4` embeddings and `gpt-4o-mini` LLM components; rerankers
are unrestricted. Other open-weight/self-trained models are directed to the
Industry division, which also accepts noncommercial/open-source projects.
Thus the current MiniLM embedding should not be presented as satisfying the
Academic embedding rule.

No GPU obligation was found in the reviewed API requirements. A model-free
CPU service can be prepared, but the reviewed rules do not explicitly settle
its Academic admission. Every division still needs participant-hosted
Add/Search endpoints, approved access, Smoke, Full and review. AML covers
its answering/evaluation; the participant covers hosting and retrieval
compute. A repository-only or local-only result is insufficient.

## LongMemEval-V2: unchanged rules and a readable submission form

The live main commit remains
[`2cc8c540bdb87fe6761629b585e727e1c4704520`](https://github.com/xiaowu0162/LongMemEval-V2/commit/2cc8c540bdb87fe6761629b585e727e1c4704520),
exactly the evaluator already documented in this project's 8 December guide.
The [official setup](https://github.com/xiaowu0162/LongMemEval-V2/blob/2cc8c540bdb87fe6761629b585e727e1c4704520/README.md)
explicitly permits an appropriate CPU PyTorch build and user-hosted
OpenAI-compatible reader endpoints. It specifies Qwen3.5-9B as reader and
GPT-5.2 as judge, with medium reasoning by default and judge credentials.
CPU retrieval is compatible with that setup; this is not evidence of a
complete CPU-only, zero-paid-API evaluation.

The [submission protocol](https://github.com/xiaowu0162/LongMemEval-V2/blob/2cc8c540bdb87fe6761629b585e727e1c4704520/leaderboard/README.md)
requires a completed **web + enterprise** pair for one selected tier
(**small or medium**). Step 1 validates complete question logs, IDs, types,
counts, model identities, method and tier. Step 2 combines compatible
operating points with a system description and one code artifact file;
question sets and haystacks must agree. The final artifact is a tar.gz
package. A limited pilot cannot substitute for complete official inputs.

The [official leaderboard](https://xiaowu0162.github.io/longmemeval-v2/)
ranks LAFS gain over its fixed accuracy/latency reference frontier and
requires maintainer validation. Our retrieval-only results cannot be
converted into that score.

The [authors' linked form](https://forms.gle/rxUpiuRKDERqpqSi9) returned
HTTP 200 at 13:17:42 China time. Its public initial page requests contact
and public-display consent and asks entrants to prepare an accessible final
package. No closed-form notice was observed. No field, sign-in, Next or
Submit action was performed, so backend acceptance remains untested.

## Next practical work

For LME-V2, prepare the full data/screenshots, a compliant reader endpoint,
authorized GPT-5.2 judging, complete two-domain results, real memory-query
latency and the evaluated source artifact. Preserve the adapter's text-only
disclosure and all image-bearing questions. For AML, keep the integration
ready and act only on a confirmed opening and appropriate model division.
No admission change found here removes those blockers.
