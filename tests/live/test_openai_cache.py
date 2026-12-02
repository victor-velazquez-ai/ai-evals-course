import pytest

from ai_evals_course.openai_client import structured_response


@pytest.mark.live
def test_live_call_requires_explicit_cache_or_live() -> None:
    with pytest.raises(RuntimeError, match="Cache miss"):
        structured_response(
            lesson_id="fixture",
            instructions="Return ok.",
            user_input="fixture",
            schema_name="fixture",
            schema={
                "type": "object",
                "properties": {"ok": {"type": "boolean"}},
                "required": ["ok"],
                "additionalProperties": False,
            },
            live=False,
            cache_root=".cache/test-openai",
        )
