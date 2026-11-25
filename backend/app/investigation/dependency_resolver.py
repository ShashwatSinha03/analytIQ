"""Dependency resolution and topological ordering for analytical plan execution."""

from collections import defaultdict, deque
from typing import Dict, List, Set
from app.core.exceptions import InvestigationValidationException
from app.schemas.planning import PlanStep


class DependencyResolver:
    """Validates step dependency DAGs and computes execution ordering."""

    @staticmethod
    def resolve_execution_order(steps: List[PlanStep]) -> List[PlanStep]:
        """Perform topological sort on plan steps ensuring prerequisites execute first.

        Raises:
            InvestigationValidationException: If dependencies are missing or circular.
        """
        step_map: Dict[str, PlanStep] = {s.step_id: s for s in steps}
        all_step_ids = set(step_map.keys())

        # Validate dependency existence and self-dependency
        for step in steps:
            for dep in step.depends_on:
                if dep == step.step_id:
                    raise InvestigationValidationException(
                        f"Step '{step.step_id}' cannot depend on itself."
                    )
                if dep not in all_step_ids:
                    raise InvestigationValidationException(
                        f"Step '{step.step_id}' depends on nonexistent step '{dep}'."
                    )

        # Build in-degree and adjacency graph
        in_degree: Dict[str, int] = {s.step_id: 0 for s in steps}
        graph: Dict[str, List[str]] = defaultdict(list)

        for step in steps:
            for dep in step.depends_on:
                graph[dep].append(step.step_id)
                in_degree[step.step_id] += 1

        # Kahn's algorithm for topological sorting
        queue = deque([s_id for s_id, deg in in_degree.items() if deg == 0])
        ordered_ids: List[str] = []

        while queue:
            curr = queue.popleft()
            ordered_ids.append(curr)

            for neighbor in graph[curr]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(ordered_ids) != len(steps):
            cycle_steps = [s_id for s_id, deg in in_degree.items() if deg > 0]
            raise InvestigationValidationException(
                f"Circular dependency detected involving steps: {cycle_steps}"
            )

        return [step_map[s_id] for s_id in ordered_ids]

    @staticmethod
    def can_step_execute(step: PlanStep, failed_steps: Set[str], completed_steps: Set[str]) -> bool:
        """Check if all prerequisite dependencies for a step have completed successfully."""
        for dep in step.depends_on:
            if dep in failed_steps or dep not in completed_steps:
                return False
        return True
