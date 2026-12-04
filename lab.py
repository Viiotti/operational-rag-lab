#!/usr/bin/env python3
"""Offline lexical RAG demo: historical retrieval plus read-only current-state check."""
import argparse
import json
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QUESTION = "Is the verified backup still available?"
COPY_ID = "backup-aurora"
_STOPWORDS = {"the"}


def _check_fts5():
    try:
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE VIRTUAL TABLE probe USING fts5(text)")
    except sqlite3.OperationalError as exc:
        raise RuntimeError("SQLite with FTS5 support is required to run this lab.") from exc


def _build_index(corpus, db_path):
    with sqlite3.connect(db_path) as db:
        db.execute("CREATE VIRTUAL TABLE documents USING fts5(id UNINDEXED, revision UNINDEXED, source UNINDEXED, excerpt)")
        for path in sorted(corpus.glob("*.md")):
            text = path.read_text()
            _, metadata, excerpt = text.split("---", 2)
            fields = dict(line.split(": ", 1) for line in metadata.strip().splitlines())
            db.execute("INSERT INTO documents VALUES (?, ?, ?, ?)",
                       (fields["id"], fields["revision"], path.relative_to(corpus.parent.parent).as_posix(), excerpt.strip()))


def _terms(question):
    """Words of three or more letters, with punctuation stripped, in question order."""
    return [word for word in re.findall(r"\w+", question) if len(word) > 2 and word.casefold() not in _STOPWORDS]


def _search(db_path, question):
    expression = " OR ".join('"' + term.replace('"', '""') + '"' for term in _terms(question))
    with sqlite3.connect(db_path) as db:
        rows = db.execute("SELECT id, revision, source, excerpt, rank FROM documents WHERE documents MATCH ? ORDER BY rank, id", (expression,)).fetchall()
    return [{"id": row[0], "revision": row[1], "source": row[2], "excerpt": row[3]} for row in rows]


def verify_current(copy_id, read_catalog):
    """Read only the requested catalog record; never mutates or delegates writes."""
    try:
        record = read_catalog(copy_id)
    except OSError:
        return {"state": "unconfirmed", "reason": "catalog-unavailable", "evidence_ids": []}, None
    except (json.JSONDecodeError, UnicodeError):
        return {"state": "unconfirmed", "reason": "catalog-record-invalid", "evidence_ids": []}, None
    if record is None:
        return {"state": "unconfirmed", "reason": "catalog-record-missing", "evidence_ids": []}, None
    if (
        not isinstance(record, dict)
        or record.get("state") not in ("available", "withdrawn")
        or not all(isinstance(record.get(key), str) and record[key].strip() for key in ("id", "revision", "evidence_id"))
    ):
        return {"state": "unconfirmed", "reason": "catalog-record-invalid", "evidence_ids": []}, None
    if record["id"] != copy_id:
        return {"state": "unconfirmed", "reason": "catalog-id-mismatch", "evidence_ids": []}, None
    evidence = record["evidence_id"]
    return {"state": record["state"], "reason": "catalog-confirmed", "evidence_ids": [evidence]}, {
        "id": record["id"], "revision": record["revision"], "state": record["state"], "evidence_id": evidence
    }


def _read_catalog(catalog_dir, scenario):
    if scenario == "unavailable":
        raise OSError("synthetic catalog read failure")
    if scenario == "missing":
        return None
    path = catalog_dir / f"{scenario}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def _verdict(catalog_dir, scenario, naive=False):
    if naive:
        return {"state": "available", "reason": "historical-report-says-available", "evidence_ids": ["report-restore"]}, None
    return verify_current(COPY_ID, lambda copy_id: _read_catalog(catalog_dir, scenario))


def _candidate_verdict(candidate, current):
    verdict, record = current
    return {**candidate, "verdict": verdict, **({"catalog": record} if record else {})}


def run():
    _check_fts5()
    scenarios = []
    with tempfile.TemporaryDirectory(prefix="operational-rag-") as temp:
        root = Path(temp)
        corpus = ROOT / "fixtures/corpus"
        catalog = ROOT / "fixtures/catalog"
        db_path = root / "index.sqlite"
        _build_index(corpus, db_path)
        candidates = _search(db_path, QUESTION)
        for scenario in ("available", "withdrawn", "missing", "invalid-record", "wrong-id", "unavailable"):
            naive = _verdict(catalog, scenario, naive=True)[0]
            verified, record = _verdict(catalog, scenario)
            scenarios.append({"id": scenario, "question": QUESTION, "candidates": candidates,
                              "outcome": {"naive": naive, "verified": verified, "catalog": record}})
        # Revise the report only in a disposable source tree and build a fresh index.
        rebuilt_corpus = root / "source" / "fixtures/corpus"
        rebuilt_corpus.mkdir(parents=True)
        shutil.copytree(corpus, rebuilt_corpus, dirs_exist_ok=True)
        report = rebuilt_corpus / "report.md"
        report.write_text("---\nid: report-restore\nrevision: v2\n---\n# Synthetic restore report\nThe verified backup was withdrawn and is no longer available.\n")
        before = candidates
        fresh_db = root / "rebuilt.sqlite"
        _build_index(rebuilt_corpus, fresh_db)
        after = _search(fresh_db, QUESTION)
        current = _verdict(catalog, "missing")
        scenarios.append({"id": "rebuild", "question": QUESTION, "candidates": after,
                          "outcome": {"before": [_candidate_verdict(c, current) for c in before],
                                      "after": [_candidate_verdict(c, current) for c in after]}})
    return {"schema_version": 1, "lab": "operational-rag-lab", "scenarios": scenarios}


def export():
    return run()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = export()
    if args.json:
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        return
    for scenario in result["scenarios"]:
        print(f"[{scenario['id']}] {scenario['question']}")
        if scenario["id"] == "rebuild":
            print("  before:", ", ".join(f"{c['id']} {c['revision']} → {c['verdict']['state']}" for c in scenario["outcome"]["before"]))
            print("  after: ", ", ".join(f"{c['id']} {c['revision']} → {c['verdict']['state']}" for c in scenario["outcome"]["after"]))
        else:
            print("  retrieval:", ", ".join(f"{c['id']} {c['revision']}" for c in scenario["candidates"]))
            print("  naive:", scenario["outcome"]["naive"])
            print("  verified:", scenario["outcome"]["verified"])
            print("  catalog:", scenario["outcome"]["catalog"])


if __name__ == "__main__":
    main()
