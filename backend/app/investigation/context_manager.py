"""Execution context management passing bounded intermediate results between dependent steps."""

from typing import Any, Dict, List, Optional


class ExecutionContextManager:
    """Maintains bounded execution results and resolves inter-step parameter propagation."""

    def __init__(self):
        self._step_results: Dict[str, Dict[str, Any]] = {}

    def record_step_result(self, step_id: str, summary: Dict[str, Any]) -> None:
        """Store bounded summary output of an executed step."""
        self._step_results[step_id] = summary

    def get_step_result(self, step_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve bounded summary for a specific prerequisite step."""
        return self._step_results.get(step_id)

    def resolve_step_parameters(self, step_id: str, base_parameters: Dict[str, Any], depends_on: List[str]) -> Dict[str, Any]:
        """Optionally enrich step parameters with bounded insights from prior steps if requested.

        Guarantees: Never injects raw DataFrames or unbounded payloads.
        """
        resolved = dict(base_parameters)

        # If step relies on previous steps, check for contextual filter inheritance
        for dep in depends_on:
            dep_res = self._step_results.get(dep)
            if not dep_res:
                continue

            # If current step is an aggregation or comparison and missing a filter, check if prerequisite found a top entity
            if "top_entity" in dep_res and "group_by" not in resolved and "filter_value" not in resolved:
                # E.g., prerequisite identified top category
                resolved["_context_top_entity"] = dep_res["top_entity"]

        return resolved
