import copy
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

import pytest

from evaluate import evaluate, hit_at_3
from retrieval import RetrievalAudit, load_fixture


@pytest.fixture
def audit():
    return RetrievalAudit(load_fixture("documents.json"))


def test_index_identity(audit):
    expected = {f"OPS-{number:02}" for number in range(1, 9)}
    assert audit.store.count_documents() == 8
    docs = audit.store.filter_documents()
    assert {doc.id for doc in docs} == expected
    assert {doc.meta["source_id"] for doc in docs} == expected
    assert {doc.meta["category"] for doc in docs} == {"backup", "access", "incident", "maintenance"}


def test_known_queries(audit):
    # Independent oracles, separate from fixture expectations.
    for query, source in [("amber pager", "OPS-03"), ("disk capacity", "OPS-08"),
                          ("restore snapshots", "OPS-01"), ("rotate tokens", "OPS-06")]:
        assert source in audit.retrieve(query)["retrieved_ids"]


def test_category_isolation(audit):
    assert audit.retrieve("restore", "backup")["retrieved_ids"] == ["OPS-01"]
    assert audit.retrieve("restore", "incident")["retrieved_ids"] == ["OPS-04"]
    assert audit.retrieve("rollback", "backup") == {"retrieved_ids": [], "status": "no_match"}
    assert audit.retrieve("restore", "missing")["retrieved_ids"] == []


@pytest.mark.parametrize("query", ["", "   ", "! ?", "quasar zeppelin", "x"])
def test_no_match(audit, query):
    response = {"retrieved_ids": [], "status": "no_match"}
    assert audit.retrieve(query) == response
    assert RetrievalAudit([]).retrieve(query) == response


def test_empty_corpus_known_query():
    assert RetrievalAudit([]).retrieve("restore") == {"retrieved_ids": [], "status": "no_match"}


def test_duplicate_document_rejected():
    docs = load_fixture("documents.json")
    with pytest.raises(ValueError, match="Duplicate"):
        RetrievalAudit(docs + [docs[0]])


@pytest.mark.parametrize("bad", [None, 7, "x" * 257])
def test_invalid_query(audit, bad):
    with pytest.raises(ValueError, match="256"):
        audit.retrieve(bad)


def test_hit_at_3():
    assert hit_at_3(["a", "b", "c", "d"], ["d"]) == 0
    assert hit_at_3(["a", "b", "c"], ["c", "z"]) == 1
    assert hit_at_3(["a", "a"], ["a"]) == 1
    assert hit_at_3([], ["a"]) == 0
    assert hit_at_3(["a"], []) == 0


def test_evaluation_and_wrong_expected_id(audit):
    queries = load_fixture("queries.json")
    report = evaluate(audit, queries)
    assert report["passed"] is True
    assert report["mean_hit_at_3"] == 1.0
    assert len(report["queries"]) == 12
    wrong = copy.deepcopy(queries)
    wrong[0]["expected_ids"] = ["INTENTIONALLY-WRONG"]
    failed = evaluate(audit, wrong)
    assert failed["passed"] is False
    assert failed["queries"][0]["hit_at_3"] == 0
    assert failed["mean_hit_at_3"] == pytest.approx(8 / 9)


def test_duplicate_query_rejected(audit):
    query = load_fixture("queries.json")[0]
    with pytest.raises(ValueError, match="unique"):
        evaluate(audit, [query, query])


def test_tie_order_and_top_three():
    docs = [{"source_id": value, "category": "tie", "content": "shared token"}
            for value in ["D", "B", "C", "A"]]
    assert RetrievalAudit(docs).retrieve("shared")["retrieved_ids"] == ["A", "B", "C"]
    assert RetrievalAudit(docs[::-1]).retrieve("shared")["retrieved_ids"] == ["A", "B", "C"]


def test_network_denied():
    assert os.environ["HAYSTACK_TELEMETRY_ENABLED"] == "false"
    with pytest.raises(PermissionError, match="blocked"):
        socket.create_connection(("example.com", 443))
    with socket.socket() as sock:
        with pytest.raises(PermissionError, match="socket.connect"):
            sock.connect(("203.0.113.1", 443))
        with pytest.raises(PermissionError, match="socket.bind"):
            sock.bind(("127.0.0.1", 0))


def test_telemetry_before_import():
    code = '''
import os, sys
os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "true"
class ImportCheck:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "haystack":
            assert os.environ["HAYSTACK_TELEMETRY_ENABLED"] == "false"
            assert __import__("offline")._installed
        return None
sys.meta_path.insert(0, ImportCheck())
import retrieval
from haystack.telemetry import _telemetry
assert _telemetry.telemetry is None
'''
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_demo_is_deterministic():
    root = Path(__file__).resolve().parents[1]
    outputs = [subprocess.run([sys.executable, str(root / "evaluate.py")],
                             capture_output=True, text=True, check=True).stdout for _ in range(2)]
    assert outputs[0] == outputs[1]
    assert json.loads(outputs[0])["passed"] is True
