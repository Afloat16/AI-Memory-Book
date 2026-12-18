# Prospective extension decision · 2026-12-18 04:56 UTC

The earlier 38 kB 10M result was 60.31, with multi-session and
event ordering the weakest dimensions. Preserve those scores and every
previously selected excerpt. Test the new frozen 98 kB compact variant on
all 200 public inputs. Use only message positions for the source audit.
Exclude unmarked questions or invalid placeholders from that diagnostic
only. Proceed to question answering if the selector keeps every old
excerpt and adds at least ten percentage points of individual cited
message coverage across all eligible questions, or at least eight
new fully covered questions across the two weak dimensions combined.

Use one complete run on the public split with unchanged answer and judge
prompts, gpt-6-luna high with a uniform 12,288-token ceiling and
gpt-4o-mini-2024-07-18, temperature zero. No per-item selection, dropped
questions or repeat grading. Report both runs regardless of outcome.
With a complete run use this latest variant as the primary 10M entry
even if the score falls. The response transport must never
exceed one US dollar for the whole run. Do not start if full coverage is
implausible within this limit.

The 88 kB retrieval extension did not meet these criteria. This new
variant first improved exact synthetic spans over a simple equal-budget
expansion. Apply the same public source requirements before any model call.
No further selector will be screened on this split during this round.
