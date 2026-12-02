"""Acuerdo, kappa, Wilson y bootstrap pareado con tests de referencia."""

from __future__ import annotations

import math
import random
from typing import Any


def confusion(reference: list[str], predicted: list[str]) -> dict[str, dict[str, int]]:
    labels = ("pass", "fail")
    return {
        truth: {
            guess: sum(r == truth and p == guess for r, p in zip(reference, predicted, strict=True))
            for guess in labels
        }
        for truth in labels
    }


def agreement(reference: list[str], predicted: list[str]) -> float:
    return sum(r == p for r, p in zip(reference, predicted, strict=True)) / len(reference)


def cohens_kappa(reference: list[str], predicted: list[str]) -> float | None:
    n = len(reference)
    observed = agreement(reference, predicted)
    pass_r = reference.count("pass") / n
    pass_p = predicted.count("pass") / n
    expected = pass_r * pass_p + (1 - pass_r) * (1 - pass_p)
    return None if math.isclose(expected, 1.0) else (observed - expected) / (1 - expected)


def recall_by_class(reference: list[str], predicted: list[str]) -> dict[str, float]:
    values = {}
    for label in ("pass", "fail"):
        positives = sum(item == label for item in reference)
        values[label] = (
            sum(r == label and p == label for r, p in zip(reference, predicted, strict=True))
            / positives
        )
    return values


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n <= 0:
        raise ValueError("n debe ser positivo")
    p = successes / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def paired_bootstrap_delta(
    baseline: list[float], candidate: list[float], repetitions: int = 5000, seed: int = 20261202
) -> dict[str, Any]:
    if len(baseline) != len(candidate) or not baseline:
        raise ValueError("las muestras pareadas deben tener el mismo n positivo")
    rng = random.Random(seed)
    deltas = []
    n = len(baseline)
    for _ in range(repetitions):
        indexes = [rng.randrange(n) for _ in range(n)]
        deltas.append(sum(candidate[i] - baseline[i] for i in indexes) / n)
    deltas.sort()
    low = deltas[int(0.025 * repetitions)]
    high = deltas[min(repetitions - 1, int(0.975 * repetitions))]
    observed = sum(c - b for b, c in zip(baseline, candidate, strict=True)) / n
    return {
        "n": n,
        "repetitions": repetitions,
        "seed_for_resampling_only": seed,
        "delta": observed,
        "ci_95": [low, high],
    }


def calibration_report(reference: list[str], predicted: list[str]) -> dict[str, Any]:
    matrix = confusion(reference, predicted)
    raw = agreement(reference, predicted)
    kappa = cohens_kappa(reference, predicted)
    recalls = recall_by_class(reference, predicted)
    return {
        "n": len(reference),
        "confusion_matrix_rows_reference_columns_judge": matrix,
        "agreement": raw,
        "cohens_kappa": kappa,
        "recall": recalls,
        "agreement_ci_95_wilson": list(wilson(round(raw * len(reference)), len(reference))),
    }
