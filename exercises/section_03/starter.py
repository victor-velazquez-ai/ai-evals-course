"""Contrato mínimo para una etiqueta trazable."""

REQUIRED = {"source", "producer", "rubric_version", "reference_label"}


def missing_provenance(label: dict[str, str]) -> list[str]:
    return sorted(field for field in REQUIRED if not label.get(field))


if __name__ == "__main__":
    example = {
        "source": "course-03-gold",
        "producer": "deterministic-contract",
        "rubric_version": "judge-v1",
        "reference_label": "pass",
    }
    assert missing_provenance(example) == []
    print("Procedencia completa")
