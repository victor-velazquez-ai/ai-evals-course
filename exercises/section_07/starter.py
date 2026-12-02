"""Gate offline con umbrales declarados antes de la corrida."""


def gate(global_rate: float, slices: dict[str, float], *, minimum: float) -> dict[str, object]:
    failed = sorted(name for name, value in slices.items() if value < minimum)
    passed = global_rate >= minimum and not failed
    return {"passed": passed, "failed_slices": failed, "minimum": minimum}


if __name__ == "__main__":
    result = gate(0.95, {"authorization": 0.75, "retrieval": 1.0}, minimum=0.9)
    assert result == {"passed": False, "failed_slices": ["authorization"], "minimum": 0.9}
    print(result)
