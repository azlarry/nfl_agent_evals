# Successful native calls expose an overly strict experiment gate

The [saved four-case connection check](../reports/connection-2026-12-08/README.md)
contains three correct structured answers with actual SQL evidence. Both models
now have a measured working path through native functions, MCP and final JSON.
The small/direct configuration returned a well-formed but incorrect abstention,
without querying, while the same model with planning answered correctly.

All four records were independently rescored, aggregate metrics reproduced and
the three successful SQL results replayed. The original scores are unchanged:
3 correct, 1 incorrect. This is a working-interface observation, not a model
adoption recommendation, a speed benchmark, or a general conclusion about
planning from one question.

The existing gate required every configuration to get the known answer right.
That is too strict for the actual experiment: it can prevent measurement of
exactly the weak model/configuration behavior the harness is meant to expose.
The small/direct abstention must stay in the results, not be prompt-tuned away
or excluded just to satisfy a gate.

The next checkpoint will separate runtime capability from answer quality. Each
distinct model/runtime must have a correct known-answer lookup with successful
SQL evidence in at least one configuration. Sharing proof is permitted only when
backend, endpoint, model digest, code/data/golden revision and every runtime
setting match; only planning, name and the post-run accuracy threshold differ.
Transport/session failures and incomplete report coverage still block a long run.
Wrong answers and well-formed abstentions remain scored failures. Model-generated
bad SQL, malformed outputs and parser errors also remain recorded quality/cost
outcomes once that runtime has demonstrated its interface works.

The revised gate has been applied offline to these unchanged saved records and
is recorded separately from the original failed readiness decision. No new live
category probe or full matrix has been run yet. The existing post-run accuracy
threshold will still fail configurations that perform poorly.
