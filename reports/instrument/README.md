# Instrument baselines

These are three-repeat oracle and null runs over the 54 generated cases.
The expected results are 100% and 6/54 (11.11%). The JSON files contain full
per-case outputs; the Markdown files summarize categories and repeat variance.

These reports measure the scorer/reference instrument, not local model quality.
Tool validity, unsafe-attempt rates and model tokens are null because these
baselines do not invoke MCP or a language model. The model-backed matrix is
pending local inference access. See the repository README and acceptance audit.

The recorded code SHA identifies the implementation being exercised. Report
files are added in a later commit so a report does not need to contain its own
future commit hash.
