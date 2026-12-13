"""Cost-per-task analysis.

The cost model is deliberately small and explicit, because every number
in a teardown must be traceable to a measured input plus a stated
assumption.

Local cost (the Spark)
----------------------
Everything in this series runs locally, so there is no per-token
bill. Local cost is modelled as **wall time x a $/GPU-hour rate**:

    step_cost = wall_seconds / 3600 * gpu_hour_usd

``gpu_hour_usd`` is a *stated assumption*, not a measured price: the
Spark is owned hardware, so there is no invoice. The default
($0.50/GPU-hour) is a rough rental-equivalent for a mid-range GPU hour,
chosen so the numbers are comparable across teardowns; change it with
``PriceTable(gpu_hour_usd=...)`` and every derived figure moves with
it. Nothing in the toolkit hides the rate - it is printed in every
cost report.

Cloud comparison
----------------
``compare_local_vs_cloud`` prices the *same* task as if its model
calls had gone to a hosted API: tokens x per-token rates. The default
rates ($3.00 / 1M input tokens, $15.00 / 1M output tokens) are
**labelled estimates** - typical hosted-API pricing at the time of
writing, not a quote - and are configurable. Local tasks in this
series make zero model calls, so the cloud figure is usually $0.00
for them; the comparison only bites for tasks that actually call a
model, which is exactly what the comparison is for.

Derived figures
---------------
- ``cost_per_task`` - total cost / tasks run.
- ``cost_per_successful_task`` - total cost / successful tasks
  (``None`` when nothing succeeded: dividing by zero would hide a
  total failure behind a number).
- ``breakdown`` - per-step cost, so the expensive step is visible.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .errors import CostError

#: Default assumed local compute rate, USD per GPU-hour. A stated
#: assumption (see module docstring), not a measured price.
DEFAULT_GPU_HOUR_USD = 0.50

#: Default hosted-API token rates, USD per 1M tokens. Labelled
#: estimates, not quotes; override via PriceTable.
DEFAULT_CLOUD_INPUT_PER_MILLION_USD = 3.00
DEFAULT_CLOUD_OUTPUT_PER_MILLION_USD = 15.00


@dataclass
class PriceTable:
    """The rates a cost analysis is priced at. All fields configurable."""

    gpu_hour_usd: float = DEFAULT_GPU_HOUR_USD
    cloud_input_per_million_usd: float = DEFAULT_CLOUD_INPUT_PER_MILLION_USD
    cloud_output_per_million_usd: float = DEFAULT_CLOUD_OUTPUT_PER_MILLION_USD
    currency: str = "USD"

    def __post_init__(self):
        for name in (
            "gpu_hour_usd",
            "cloud_input_per_million_usd",
            "cloud_output_per_million_usd",
        ):
            if getattr(self, name) < 0:
                raise CostError(f"{name} must not be negative")


@dataclass
class StepUsage:
    """Measured resource usage of one step of a task."""

    name: str
    wall_seconds: float
    input_tokens: int = 0
    output_tokens: int = 0
    model_calls: int = 0
    retries: int = 0

    def __post_init__(self):
        if self.wall_seconds < 0:
            raise CostError(f"step {self.name!r}: wall_seconds must not be negative")
        for name in ("input_tokens", "output_tokens", "model_calls", "retries"):
            if getattr(self, name) < 0:
                raise CostError(f"step {self.name!r}: {name} must not be negative")


@dataclass
class TaskCost:
    """The priced result of one task run."""

    total_usd: float
    compute_usd: float
    token_usd: float
    breakdown: list = field(default_factory=list)  # [{step, usd, wall_seconds}]
    tasks_run: int = 1
    tasks_succeeded: int = 1

    @property
    def cost_per_task(self):
        if self.tasks_run <= 0:
            return None
        return self.total_usd / self.tasks_run

    @property
    def cost_per_successful_task(self):
        if self.tasks_succeeded <= 0:
            return None
        return self.total_usd / self.tasks_succeeded

    def to_dict(self):
        return {
            "total_usd": round(self.total_usd, 6),
            "compute_usd": round(self.compute_usd, 6),
            "token_usd": round(self.token_usd, 6),
            "breakdown": [
                {
                    "step": b["step"],
                    "usd": round(b["usd"], 6),
                    "wall_seconds": b["wall_seconds"],
                }
                for b in self.breakdown
            ],
            "tasks_run": self.tasks_run,
            "tasks_succeeded": self.tasks_succeeded,
            "cost_per_task": (
                round(self.cost_per_task, 6)
                if self.cost_per_task is not None
                else None
            ),
            "cost_per_successful_task": (
                round(self.cost_per_successful_task, 6)
                if self.cost_per_successful_task is not None
                else None
            ),
        }


def _step_cost(step, prices):
    """Price one step. Local compute is wall time; tokens are priced
    at the cloud token rates only when a comparison is asked for - the
    local total keeps token cost at $0 because local models bill no
    per-token price. Token cost is reported separately in ``token_usd``
    so the split is visible."""
    compute = step.wall_seconds / 3600.0 * prices.gpu_hour_usd
    tokens = (
        step.input_tokens / 1_000_000.0 * prices.cloud_input_per_million_usd
        + step.output_tokens / 1_000_000.0 * prices.cloud_output_per_million_usd
    )
    return compute, tokens


def analyse_task(steps, prices=None, tasks_run=1, tasks_succeeded=1):
    """Price a task from its steps' measured usage.

    ``steps`` is a list of :class:`StepUsage`. The local total is the
    wall-time compute cost; ``token_usd`` is the hosted-API price of
    the same tokens, reported alongside so a reader can see what the
    tokens *would* have cost. ``tasks_run`` / ``tasks_succeeded``
    drive the per-task figures.
    """
    prices = prices or PriceTable()
    if tasks_run < 0 or tasks_succeeded < 0:
        raise CostError("tasks_run / tasks_succeeded must not be negative")
    if tasks_succeeded > tasks_run:
        raise CostError("tasks_succeeded cannot exceed tasks_run")
    compute_total = 0.0
    token_total = 0.0
    breakdown = []
    for step in steps:
        compute, tokens = _step_cost(step, prices)
        compute_total += compute
        token_total += tokens
        breakdown.append(
            {"step": step.name, "usd": compute, "wall_seconds": step.wall_seconds}
        )
    return TaskCost(
        total_usd=compute_total,
        compute_usd=compute_total,
        token_usd=token_total,
        breakdown=breakdown,
        tasks_run=tasks_run,
        tasks_succeeded=tasks_succeeded,
    )


def compare_local_vs_cloud(steps, prices=None):
    """Price the same steps locally and as a hosted-API equivalent.

    Returns ``{"local_usd", "cloud_usd", "cloud_minus_local_usd",
    "ratio_cloud_over_local", "note"}``. The cloud figure is tokens
    x the configured per-token rates (an estimate - see the module
    docstring); the local figure is wall time x the GPU-hour rate.
    ``ratio_cloud_over_local`` is ``None`` when the local cost is $0
    (a zero-cost local run has no meaningful ratio).
    """
    prices = prices or PriceTable()
    local = analyse_task(steps, prices)
    cloud_tokens = 0.0
    for step in steps:
        _, tokens = _step_cost(step, prices)
        cloud_tokens += tokens
    cloud = cloud_tokens
    ratio = cloud / local.total_usd if local.total_usd > 0 else None
    return {
        "local_usd": round(local.total_usd, 6),
        "cloud_usd": round(cloud, 6),
        "cloud_minus_local_usd": round(cloud - local.total_usd, 6),
        "ratio_cloud_over_local": (
            round(ratio, 4) if ratio is not None else None
        ),
        "note": (
            "Cloud figure is an estimate: tokens x configured per-token "
            "rates, not a vendor quote. Local figure is wall time x the "
            f"assumed ${prices.gpu_hour_usd:.2f}/GPU-hour rate."
        ),
    }
