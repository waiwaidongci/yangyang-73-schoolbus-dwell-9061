from .backtest import evaluate
from .data import number, partition
from .dispatch import assign
from .spec import SETTINGS
from .split import history_split


def compute(rows, settings):
    options = {
        name: number({name: settings.get(name, default)}, name, (minimum, maximum), whole=isinstance(default, int))
        for name, (default, minimum, maximum) in SETTINGS.items()
    }
    references, candidates = partition(rows)
    training, holdout = history_split(references, options["holdout_days"], options["neighbors"])
    model, metrics = evaluate(
        training, holdout, options["selected_features"], options["neighbors"],
        options["route_coverage_target"],
    )
    items, remaining, ab_allocated = assign(candidates, model, metrics, options)
    return {
        "metrics": {
            **metrics,
            "candidate_records": len(candidates),
            "buffer_budget_seconds": options["buffer_budget_seconds"],
            "remaining_buffer_seconds": remaining,
            "allocated_buffer_seconds": options["buffer_budget_seconds"] - remaining,
            "ab_route_cap_seconds": options["ab_route_cap_seconds"],
            "ab_allocated_seconds": ab_allocated,
        },
        "items": items,
    }
