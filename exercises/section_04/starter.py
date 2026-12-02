"""Scorer pequeño con fallo localizable."""


def score_contract(expected: dict[str, object], observed: dict[str, object]) -> dict[str, object]:
    checks = [
        {
            "name": field,
            "passed": observed.get(field) == value,
            "reason_code": "ok" if observed.get(field) == value else f"{field}_mismatch",
        }
        for field, value in expected.items()
    ]
    return {"passed": all(item["passed"] for item in checks), "checks": checks}


if __name__ == "__main__":
    result = score_contract({"status": "approved"}, {"status": "pending"})
    assert result["passed"] is False
    print(result)
