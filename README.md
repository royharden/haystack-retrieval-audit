# Haystack retrieval audit

A local benchmark for Haystack's in-memory BM25 retriever. Eight fictional
operations-manual documents and twelve queries exercise source IDs, category
filters, tie ordering, hit@3, and controlled no-match behavior.

## Setup

Use Python 3.12. Dependency installation requires access to GitHub and a Python
package index. Evaluation and tests use the bundled fixtures offline.

```sh
python -m venv .venv
```

Activate the environment using the command for your shell, then install the
exact upstream source and test dependency.

```sh
python -m pip install "haystack-ai @ git+https://github.com/deepset-ai/haystack.git@4b5dd70fde2a53f1913b6856d77c6f9c1def6720" "pytest==9.0.2"
python -m pytest -q
python evaluate.py
python check_mutations.py
```

The Git commit resolves to package version 3.5.0rc0. The version alone does
not identify those source bytes. The dependency inventory records the original
environment and its license metadata.

## Evaluation

Each query returns up to three source IDs. A matching case earns a hit if at
least one expected ID appears in those results. Mean hit@3 covers the nine
matching cases. The three expected-empty cases pass when the harness returns
no match. The evaluator prints JSON and exits nonzero if a case fails.

Category filters apply before ranking. Token overlap determines whether a
ranked result qualifies, and source ID breaks score ties. The harness disables
Haystack telemetry before import and uses a Python audit hook to block socket
operations. The hook covers Python socket operations in the running process.
The benchmark measures a small synthetic lexical workload.

## License

Application source and tests are Apache-2.0. Both JSON fixtures are CC0-1.0.
Haystack and other separately installed dependencies retain their own licenses.
See PROVENANCE.md for the pinned dependency and fixture origins.
