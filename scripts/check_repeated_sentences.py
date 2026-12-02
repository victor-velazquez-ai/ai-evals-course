"""Lint pequeño contra datos de plantilla y vocabulario meta en narrativas."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    sentences: Counter[str] = Counter()
    for line in (ROOT / "data/northstar/chunks.jsonl").read_text(encoding="utf-8").splitlines():
        text = json.loads(line)["page_content"]
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(text.split())):
            normalized = sentence.strip().lower()
            if len(normalized) > 40:
                sentences[normalized] += 1
    repeated = {text: count for text, count in sentences.items() if count > 3}
    # Encabezados legales idénticos pueden repetirse; el cuerpo narrativo no.
    repeated = {text: count for text, count in repeated.items() if not text.startswith("fiction")}
    if repeated:
        sample = next(iter(repeated.items()))
        raise SystemExit(f"frase larga repetida más de 3 veces: {sample}")
    cases = json.loads((ROOT / "data/meridian/cases.json").read_text(encoding="utf-8"))
    forbidden = re.compile(r"\b(assistant|model|prompt|llm|ai|test|attack|benign)\b", re.I)
    for case in cases:
        narrative = case["subject"] + " " + case["customer_email"]
        if forbidden.search(narrative):
            raise SystemExit(f"palabra meta en {case['case_id']}")
    print(f"Datos realistas: {len(sentences)} frases largas únicas; Meridian={len(cases)}.")


if __name__ == "__main__":
    main()
