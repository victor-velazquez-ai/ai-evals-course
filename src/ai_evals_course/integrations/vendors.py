"""El mismo dataset y los outputs reales congelados (data/lessons) en Langfuse y LangSmith."""

from __future__ import annotations

import json
import os
import uuid
from typing import Any

from ..adapters.northstar import VERSIONS, replay_northstar
from ..config import ARTIFACTS_ROOT
from ..manifests import write_json
from ..scorers.deterministic import score_northstar

DATASET_NAME = "ev-course-07-portable-v1"
EXPORT_PATH = ARTIFACTS_ROOT / "vendors" / "vendor-export.json"
DESCRIPTION = (
    "Frozen real output of the course-03 generator (gpt-6-luna) from data/lessons, "
    "scored by the canonical repository contract; no provider call during upload."
)


def _portable_data() -> tuple[list[dict[str, Any]], dict[str, dict[str, dict[str, Any]]]]:
    versions: dict[str, dict[str, dict[str, Any]]] = {}
    for name in ("v1", "v2"):
        values = replay_northstar(name)[:12]
        scores = {item["query_id"]: score_northstar(item) for item in values}
        versions[name] = {
            item["query_id"]: {
                "answer": item["answer"],
                "status": item["observed_status"],
                "citations": item["citation_ids"],
                "passed": scores[item["query_id"]]["passed"],
            }
            for item in values
        }
    inputs = []
    for item in replay_northstar("v2")[:12]:
        inputs.append(
            {
                "query_id": item["query_id"],
                "question": item["question"],
                "expected_output": {
                    "status": item["expected_status"],
                    "gold_source": "course-03",
                },
                "metadata": {"slice": item["category"], "fictional": True},
            }
        )
    return inputs, versions


def _project_names(projects: Any) -> list[str]:
    values = getattr(projects, "data", projects)
    if not isinstance(values, list):
        values = [values]
    names = []
    for item in values:
        name = getattr(item, "name", None)
        if name:
            names.append(str(name))
    return names


def _langfuse(inputs: list[dict[str, Any]], versions: dict[str, Any]) -> dict[str, Any]:
    from langfuse import Evaluation, get_client

    client = get_client()
    project_names = _project_names(client.api.projects.get())
    try:
        client.create_dataset(
            name=DATASET_NAME,
            description="Course 07 portable frozen evaluation; fictional data only.",
            metadata={"course": "ev", "canonical_source": "repository"},
        )
    except Exception as exc:
        if "exist" not in str(exc).lower() and "conflict" not in str(exc).lower():
            raise
    for source in inputs:
        stable_id = str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"langfuse:{DATASET_NAME}:{source['query_id']}")
        )
        client.create_dataset_item(
            id=stable_id,
            dataset_name=DATASET_NAME,
            input={"query_id": source["query_id"], "question": source["question"]},
            expected_output=source["expected_output"],
            metadata=source["metadata"],
        )
    dataset = client.get_dataset(DATASET_NAME)
    exports = []
    for version in ("v1", "v2"):
        outputs = versions[version]

        def make_task(output_map):
            def task(**kwargs):
                dataset_item = kwargs["item"]
                value = (
                    dataset_item.input
                    if not isinstance(dataset_item, dict)
                    else dataset_item["input"]
                )
                return output_map[value["query_id"]]

            return task

        def evaluator(*, output, **kwargs):
            _ = kwargs
            return Evaluation(
                name="ev-contract-pass",
                value=1.0 if output["passed"] else 0.0,
                comment="Deterministic repository scorer; no provider call.",
            )

        result = dataset.run_experiment(
            name=f"ev-northstar-{version}",
            description=DESCRIPTION,
            task=make_task(outputs),
            evaluators=[evaluator],
            max_concurrency=1,
            metadata={
                "course": "07",
                "version": version,
                "configuration": VERSIONS[version],
                "openai_calls": 0,
            },
        )
        exports.append(
            {
                "version": version,
                "experiment_id": result.experiment_id,
                "experiment_url": result.experiment_url,
                "dataset_run_id": result.dataset_run_id,
                "dataset_run_url": result.dataset_run_url,
                "trace_ids": [item.trace_id for item in result.item_results],
                "scores": [
                    {
                        "query_id": source["query_id"],
                        "contract_pass": outputs[source["query_id"]]["passed"],
                    }
                    for source in inputs
                ],
            }
        )
    client.flush()
    return {
        "sdk": "langfuse==5.3.0",
        "project_names_read_from_api": project_names,
        "dataset_name": DATASET_NAME,
        "runs": exports,
    }


def _langsmith(inputs: list[dict[str, Any]], versions: dict[str, Any]) -> dict[str, Any]:
    for name in ("LANGSMITH_AGENT_ID", "LANGSMITH_AGENT_ENVIRONMENT"):
        os.environ.pop(name, None)
    from langsmith import Client

    client = Client()
    try:
        dataset = client.read_dataset(dataset_name=DATASET_NAME)
    except Exception:
        dataset = client.create_dataset(
            DATASET_NAME,
            description="Course 07 portable frozen evaluation; fictional data only.",
            metadata={"course": "ev", "canonical_source": "repository"},
        )
    examples = []
    for item in inputs:
        examples.append(
            {
                "id": str(
                    uuid.uuid5(uuid.NAMESPACE_URL, f"langsmith:{DATASET_NAME}:{item['query_id']}")
                ),
                "inputs": {"query_id": item["query_id"], "question": item["question"]},
                "outputs": item["expected_output"],
                "metadata": item["metadata"],
            }
        )
    existing_examples = list(client.list_examples(dataset_id=dataset.id, limit=1))
    if not existing_examples:
        client.create_examples(dataset_id=dataset.id, examples=examples, max_concurrency=1)
    exports = []

    def query_id(run_inputs: dict[str, Any]) -> str:
        if "query_id" in run_inputs:
            return str(run_inputs["query_id"])
        for value in run_inputs.values():
            if isinstance(value, dict) and "query_id" in value:
                return str(value["query_id"])
        raise KeyError("query_id no está en los inputs exportados")

    for version in ("v1", "v2"):
        outputs = versions[version]

        def make_target(output_map):
            def target(values: dict[str, Any]) -> dict[str, Any]:
                return output_map[values["query_id"]]

            return target

        def evaluator(run, example):
            _ = example
            passed = bool(run.outputs["passed"])
            return {
                "key": "ev-contract-pass",
                "score": 1 if passed else 0,
                "comment": "Deterministic repository scorer; no provider call.",
            }

        results = client.evaluate(
            make_target(outputs),
            data=DATASET_NAME,
            evaluators=[evaluator],
            experiment_prefix=f"ev-northstar-{version}",
            description=DESCRIPTION,
            max_concurrency=1,
            metadata={
                "course": "07",
                "version": version,
                "configuration": VERSIONS[version],
                "openai_calls": 0,
            },
            blocking=True,
        )
        rows = list(results)
        experiment_name = str(getattr(results, "experiment_name", ""))
        exports.append(
            {
                "version": version,
                "experiment_name": experiment_name,
                "experiment_id": str(getattr(results, "experiment_id", "")),
                "experiment_url": getattr(results, "url", None),
                "trace_ids": [str(item["run"].id) for item in rows],
                "scores": [
                    {
                        "trace_id": str(item["run"].id),
                        "query_id": query_id(item["run"].inputs),
                        "contract_pass": bool(item["run"].outputs["passed"]),
                    }
                    for item in rows
                ],
            }
        )
    return {
        "sdk": "langsmith==0.16.5",
        "dataset_name": DATASET_NAME,
        "dataset_id": str(dataset.id),
        "runs": exports,
        "agent_addressing_variables_unset": True,
    }


def _repair_langsmith_urls(report: dict[str, Any]) -> None:
    """Recupera URLs computadas por el SDK para exports previos incompletos."""
    section = report.get("langsmith")
    if not section:
        return
    from langsmith import Client

    client = Client()
    dataset_id = section["dataset_id"]
    for run in section["runs"]:
        if run.get("experiment_url"):
            continue
        project = client.read_project(project_name=run["experiment_name"])
        project_url = getattr(project, "url", None)
        if project_url:
            base_url = project_url.split("?")[0].split("/projects/p/")[0]
            run["experiment_url"] = (
                f"{base_url}/datasets/{dataset_id}/compare?selectedSessions={project.id}"
            )


def run_vendors(vendor: str) -> dict[str, Any]:
    if vendor == "offline":
        if not EXPORT_PATH.exists():
            raise RuntimeError("No existe export vendor; ejecute --vendor both una vez")
        return json.loads(EXPORT_PATH.read_text(encoding="utf-8"))
    inputs, versions = _portable_data()
    if EXPORT_PATH.exists():
        report = json.loads(EXPORT_PATH.read_text(encoding="utf-8"))
    else:
        report = {
            "schema_version": 1,
            "dataset_cases": len(inputs),
            "runs_per_vendor": 2,
            "openai_calls": 0,
            "vendors_completed": [],
            "canonical_inputs": inputs,
        }
    if vendor in {"langsmith", "both"}:
        _repair_langsmith_urls(report)
    if vendor in {"langfuse", "both"} and "langfuse" not in report:
        report["langfuse"] = _langfuse(inputs, versions)
        report["vendors_completed"].append("langfuse")
    if vendor in {"langsmith", "both"} and "langsmith" not in report:
        report["langsmith"] = _langsmith(inputs, versions)
        report["vendors_completed"].append("langsmith")
    report["vendors_completed"] = sorted(set(report["vendors_completed"]))
    write_json(EXPORT_PATH, report)
    return report
