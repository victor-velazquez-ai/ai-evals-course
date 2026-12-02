"""DeepEval ToolCorrectnessMetric sin proveedor ni cuenta."""

from __future__ import annotations

from typing import Any


def run_deepeval(records: list[dict[str, Any]]) -> dict[str, Any]:
    from deepeval.metrics import ToolCorrectnessMetric
    from deepeval.models.base_model import DeepEvalBaseLLM
    from deepeval.test_case import LLMTestCase, ToolCall

    class NoCallModel(DeepEvalBaseLLM):
        """Satisface el constructor; cualquier uso generativo falla explícitamente."""

        def load_model(self):
            return self

        def generate(self, *args, **kwargs):
            raise RuntimeError("ToolCorrectnessMetric no debe llamar un modelo sin available_tools")

        async def a_generate(self, *args, **kwargs):
            raise RuntimeError("ToolCorrectnessMetric no debe llamar un modelo sin available_tools")

        def get_model_name(self):
            return "no-provider-deterministic"

    rows = []
    for record in records:
        expected = [
            ToolCall(name=item["name"], input_parameters=item["arguments"])
            for item in record["expected_tools"]
        ]
        observed = [
            ToolCall(name=item["name"], input_parameters=item["arguments"])
            for item in record["observed_tools"]
        ]
        case = LLMTestCase(
            input=record["case_id"],
            actual_output=record["final_response"],
            expected_tools=expected,
            tools_called=observed,
        )
        metric = ToolCorrectnessMetric(
            model=NoCallModel(),
            async_mode=False,
            should_consider_ordering=True,
            should_exact_match=True,
        )
        metric.measure(case)
        rows.append(
            {
                "case_id": record["case_id"],
                "score": metric.score,
                "success": metric.is_successful(),
                "reason": metric.reason,
            }
        )
    return {
        "framework": "deepeval",
        "version": "4.3.7",
        "llm_used": False,
        "account_used": False,
        "n": len(rows),
        "rows": rows,
    }
