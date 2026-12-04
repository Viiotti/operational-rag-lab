# Operational RAG Lab

A restore report can show that a backup was available at one point without proving that it is available now. This synthetic lab compares lexical retrieval over historical documents with a separate, read-only lookup in the current catalog. It uses no real data, network, models, or external services.

## Run

Requires Python 3 with SQLite FTS5 support. There are no external dependencies.

```sh
python3 lab.py
python3 lab.py --json
python3 -m unittest discover -v
```

`python3 lab.py` prints each scenario. `--json` emits deterministic JSON only (`schema_version: 1`, `lab: operational-rag-lab`); the canonical export is `fixtures/expected.json`.

Excerpt from the recorded run when the catalog disagrees with the report:

```text
[withdrawn] Is the verified backup still available?
  retrieval: report-restore v1, policy-retention v1
  naive: {'state': 'available', 'reason': 'historical-report-says-available', 'evidence_ids': ['report-restore']}
  verified: {'state': 'withdrawn', 'reason': 'catalog-confirmed', 'evidence_ids': ['catalog-withdrawn']}
```

## Export contract

The comparison scenarios have IDs `available`, `withdrawn`, `missing`, `invalid-record`, `wrong-id`, and `unavailable`. Each includes `question`, `candidates`, and `outcome`. A candidate has `id`, `revision`, a relative `source`, and an `excerpt`. `outcome.naive` and `outcome.verified` contain `state`, `reason`, and `evidence_ids`. `outcome.catalog` is either a validated record (`id`, `revision`, `state`, and `evidence_id`) or `null`. A missing record, failed read, or mismatched ID does not confirm availability or withdrawal.

The `rebuild` scenario compares `outcome.before` and `outcome.after` candidate lists. Each candidate includes retrieval data and a `verdict` (`state`, `reason`, and `evidence_ids`), plus `catalog` when a valid record is available. Both sides use the same read-only catalog. The report revision changes from v1 to v2 in a temporary copy of the source, then a fresh FTS5 index is built. No fixture in the checkout is changed.

## Design

```text
Synthetic Markdown -> disposable SQLite FTS5 index -> historical candidates
Synthetic JSON catalog -> lookup by requested ID -> current verdict
```

The historical query is the same in naive and verified modes, with ties broken by ID. Naive mode repeats the report's state; verified mode confirms only a valid catalog record. The index is derived and can be rebuilt. It is not a source of current state.

## Sources and license

- [SQLite FTS5](https://www.sqlite.org/fts5.html) is the lexical search engine used here.
- [NVIDIA RAG Blueprint: ingestion](https://github.com/NVIDIA-AI-Blueprints/rag/blob/7406dc7dedd6/docs/api-ingestor.md), [evaluation](https://github.com/NVIDIA-AI-Blueprints/rag/blob/7406dc7dedd6/scripts/eval/README.md), [observability](https://github.com/NVIDIA-AI-Blueprints/rag/blob/7406dc7dedd6/docs/observability.md), and [AI-Q Deep Researcher](https://docs.nvidia.com/aiq-blueprint/2.2.1/architecture/agents/deep-researcher.html) informed the design. No code or resources from those projects are included.

The fixtures and code in this lab are original and synthetic. The distribution license has not been defined. Do not reuse or redistribute them before license review.
