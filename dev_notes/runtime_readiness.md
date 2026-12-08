# Runtime readiness is separate from experimental answer quality

The preceding evidence commit preserves all four live lookup reports, including
the small/direct cannot_answer result and its zero score. The scorer, expected
answers, agent prompts, model configuration and native backend implementation
are unchanged by this checkpoint. Only experiment orchestration/readiness changes.

The runtime gate requires at least one correct known-answer lookup with successful
SQL evidence for each distinct model/runtime. A planning variant may demonstrate
capability for its direct variant only when every setting except name, planning
and accuracy threshold agrees. Backend, endpoint, model digest, code state,
dataset/golden hashes, context, decoding and resource limits must match. A larger
model, a different context size or an older code revision cannot lend proof.

The initial four checks still run. A successful connection proof is retained
during the broader probe so a subsequent wrong answer does not erase observed
capability. Readiness diagnostics contain quality_failures and the explicit
supporting_configurations in addition to blocking issues. ready means the
experiment may collect data, not that every configuration answered correctly.

Missing/duplicate case records, invalid saved contracts, missing provenance,
non-parser HTTP errors and unexpected transport/session errors still block a
long run. Once the runtime has a demonstrated working path, false abstentions,
wrong values, bad SQL, malformed model output and known model tool-parser errors
remain measured quality/cost failures. They are not silently repaired or omitted.
The final per-configuration accuracy threshold remains unchanged; the full runner
finishes collecting reports before returning a quality-gate failure.

The proposed rule was evaluated offline against the unchanged four saved reports:
both runtimes have proof, all four may be measured, and small/direct still fails
its question. This offline policy assessment is labeled separately from the
original ready=false file. No new live full-model results are claimed.

Regression tests anchor the rule to the actual saved reports and verify that
wrong abstentions stay wrong, models cannot borrow another model's proof,
runtime settings and source/data revisions must match, transport failures still
block, malformed model outputs stay counted, and missing case data cannot pass.
The existing native-protocol and oracle/null checks continue to pass.
