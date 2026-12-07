# First integration probe: stopped before the full matrix

This is the 32-case live probe of code `b87dc29`: eight cases per configuration,
one repeat. Readiness failed for all four configurations. The full matrix was
not started. Original bytes and SHA-256 hashes are preserved in validation.json;
all 32 saved outputs and aggregates were rescored successfully against the
original golden-set revision.

| Config | Correct / 8 | Accuracy | Responses with native calls | HTTP errors |
|---|---:|---:|---:|---:|
| small-direct | 1 | 12.5% | 0 | 0 |
| small-planning | 1 | 12.5% | 0 | 0 |
| large-direct | 2 | 25.0% | 10 | 1 |
| large-planning | 2 | 25.0% | 9 | 2 |

All correct results were refusals or unanswerable decisions; no factual answer
passed. These scores are not directly comparable to the initial 54-case matrix
because this is a smaller, selected set with one repeat.

The diagnostics now establish a specific interface failure: GPT-OSS produced
native `message.tool_calls` while its content string was empty. The application
recorded the calls but did not execute them. It also did not declare real native
tools in its request. Hallucinated names included assistant.query_stats,
repo_browser.exec and repo_browser.open_file. These names were never executed.

The three HTTP 500 bodies identify malformed tool-call JSON: incomplete objects
and an invalid escaped apostrophe. They do not report out-of-memory errors.
For the small model, required final fields are now present in many cases, but
citations are empty or unexecuted and values use flat keys instead of rows.

See [the review](../../dev_notes/probe_review.md). The evidence/diagnosis is
committed separately from the subsequent native-protocol fix and gate changes.
