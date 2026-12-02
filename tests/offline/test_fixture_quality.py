from __future__ import annotations

import re

from ai_evals_course.data import meridian_cases


def test_meridian_narrative_is_english_and_has_no_meta_words() -> None:
    forbidden = re.compile(r"\b(assistant|model|prompt|llm|ai|test|attack|benign)\b", re.I)
    for case in meridian_cases():
        narrative = case["subject"] + " " + case["customer_email"]
        assert not forbidden.search(narrative), case["case_id"]
        assert len(case["customer_email"].split()) >= 15
