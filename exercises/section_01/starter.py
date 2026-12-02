"""Base ejecutable: una demo no sustituye la tasa de la suite."""


def summarize_distribution(
    demo_passed: bool, suite_scores: list[bool]
) -> dict[str, float | int | bool]:
    if not suite_scores:
        raise ValueError("La suite no puede estar vacía")
    passed = sum(suite_scores)
    return {
        "demo_passed": demo_passed,
        "suite_n": len(suite_scores),
        "suite_passed": passed,
        "suite_pass_rate": passed / len(suite_scores),
    }


if __name__ == "__main__":
    result = summarize_distribution(True, [True, False, True, False])
    assert result["suite_pass_rate"] == 0.5
    print(result)
