"""Agrupa códigos conservando la trazabilidad de cada observación."""

from collections import defaultdict


def group_evidence(rows: list[dict[str, str]]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        grouped[row["open_code"]].append(row["evidence_id"])
    return {code: sorted(ids) for code, ids in sorted(grouped.items())}


if __name__ == "__main__":
    sample = [
        {"open_code": "citation_not_retrieved", "evidence_id": "q17"},
        {"open_code": "citation_not_retrieved", "evidence_id": "q31"},
    ]
    assert group_evidence(sample)["citation_not_retrieved"] == ["q17", "q31"]
    print(group_evidence(sample))
