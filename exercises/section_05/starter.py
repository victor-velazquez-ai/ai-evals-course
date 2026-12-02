"""Agrega repeticiones sin ocultar su desacuerdo."""

from collections import Counter


def majority_verdict(verdicts: list[str]) -> dict[str, object]:
    if not verdicts or any(item not in {"pass", "fail"} for item in verdicts):
        raise ValueError("Use una lista no vacía de pass/fail")
    counts = Counter(verdicts)
    winner = "pass" if counts["pass"] >= counts["fail"] else "fail"
    return {"verdict": winner, "agreement": max(counts.values()) / len(verdicts)}


if __name__ == "__main__":
    assert majority_verdict(["pass", "fail", "pass"])["verdict"] == "pass"
    print(majority_verdict(["pass", "fail", "pass"]))
