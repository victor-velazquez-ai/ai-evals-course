"""Suma únicamente costos observados y reconciliados."""


def observed_cost(calls: list[dict[str, object]]) -> dict[str, float | int]:
    completed = [item for item in calls if item.get("status") == "ok"]
    return {
        "completed_calls": len(completed),
        "input_tokens": sum(int(item.get("input_tokens", 0)) for item in completed),
        "output_tokens": sum(int(item.get("output_tokens", 0)) for item in completed),
        "cost_usd": round(sum(float(item.get("cost_usd", 0)) for item in completed), 10),
    }


if __name__ == "__main__":
    result = observed_cost(
        [{"status": "ok", "input_tokens": 10, "output_tokens": 2, "cost_usd": 0.001}]
    )
    assert result["cost_usd"] == 0.001
    print(result)
