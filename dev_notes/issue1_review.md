# PR #2 code and evidence review

PR: https://github.com/azlarry/nfl_agent_evals/pull/2
Issue: https://github.com/azlarry/nfl_agent_evals/issues/1

This is Codex's implementation/evidence self-review, not an independent human
approval. The review covered the diff from main (`866971b`), the saved
30-trial run evaluated at `2ecbb1a`, and the follow-up corrections below.

## Findings and corrections

1. **Reproduction after merge depended on the feature branch.** The original
   wrapper required `fix/1-multihop-schema` even from a clean main checkout. It
   now accepts a clean checkout of the caller's chosen commit. The special
   branch switch is used only for the prepared-index sandbox handoff, with
   work/index checks preserved. A real-Git fixture covers both that handoff and
   a clean main checkout after deleting the feature branch. Stub tests cover
   dirty work, mismatched index, missing branch and unexpected untracked files.
2. **Evidence checks could disappear under Python optimization.** Assertions
   protecting repeat coverage, saved scores, SQL replay and provenance are now
   explicit ValueError checks. A subprocess test runs optimized Python and
   verifies incomplete evidence is still rejected. Existing corruption tests
   continue to cover missing/duplicate trials, changed scores and SQL results.
3. **Projection-file points are not interchangeable with actuals.** Inspection
   of incorrect answers exposed differences between the two source_points
   columns. A direct database check found 9,750 mismatches among 46,355 joined
   rows; the source documentation now records this, with a pinned-row regression
   check. The measured schema already explicitly requires points from actuals.
   Its bytes are preserved so the reported 60% still refers to the exact tested
   model context. No upstream cause is inferred.

## Evidence and scope

The golden questions/expected values, configuration, model digest and database
match the historical comparison. All 30 new scores and aggregates, case/repeat
coverage and citations were checked, and all 49 unique successful SQL results
replayed. Historical subset: 30 scores and 61 successful SQL results checked.
Original report bytes and hashes remain unchanged in the archive.

Observed result: 18/30 correct, versus 0/30 historical; repeats 50%, 70%, 60%.
Five malformed-output failures, two wrong leaders, two false abstentions, two
step-budget failures and one SQL-correction failure remain scored as failures.
The week-6/week-7 design example is correct in all three repeats, but the full
eight-example acceptance milestone has not been demonstrated.

This is a historical development comparison, not a causal or held-out estimate.
No new overall-accuracy, broad safety, latency-ranking or production-readiness
claim is made. All other categories/models still refer to the earlier full run.

Final local verification: 129 tests, Ruff lint/format, oracle 54/54 and null
6/54 pass. Archived raw-file hashes and the unchanged model-facing schema hash
were rechecked after the corrections.

The remaining model limitations are documented rather than included in an
untested agent patch. No blocking code/evidence finding remains after the
corrections above. Final-head automated checks and the merge state are recorded
on the PR; review does not waive either.
