"""Print deterministic evaluation JSON; exit nonzero on any failed expectation."""

from retrieval import RetrievalAudit, load_fixture, MAX_QUERY_LENGTH

import json


def hit_at_3(retrieved: list[str], expected: list[str]) -> int:
    """Binary hit: at least one expected source in the first three results."""
    return int(bool(set(retrieved[:3]) & set(expected)))


def evaluate(audit: RetrievalAudit, queries: list[dict]) -> dict:
    results = []
    seen = set()
    for row in queries:
        if not isinstance(row, dict):
            raise ValueError("Query row must be an object")
        query_id = row.get("query_id")
        expected = row.get("expected_ids")
        query = row.get("query")
        if not isinstance(query_id, str) or not query_id.strip() or query_id in seen:
            raise ValueError("Query IDs must be unique nonempty strings")
        if not isinstance(query, str) or len(query) > MAX_QUERY_LENGTH:
            raise ValueError("Query must be a string of at most 256 characters")
        if not isinstance(expected, list) or any(
            not isinstance(value, str) or not value.strip() for value in expected
        ) or len(expected) != len(set(expected)):
            raise ValueError("expected_ids must be a list of unique nonempty strings")
        seen.add(query_id)
        response = audit.retrieve(query, row.get("category"))
        hit = hit_at_3(response["retrieved_ids"], expected)
        passed = bool(hit) if expected else response["status"] == "no_match"
        results.append({"query_id": query_id, "expected_ids": expected,
                        **response, "hit_at_3": hit, "passed": passed})
    matched = [row for row in results if row["expected_ids"]]
    return {
        "queries": results,
        "mean_hit_at_3": sum(row["hit_at_3"] for row in matched) / len(matched) if matched else None,
        "passed": bool(results) and all(row["passed"] for row in results),
    }


def main() -> int:
    report = evaluate(RetrievalAudit(load_fixture("documents.json")), load_fixture("queries.json"))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
