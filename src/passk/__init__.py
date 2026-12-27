"""passk: agent reliability statistics, honestly.

Computes pass@k and pass^k from per-problem success counts, with
confidence intervals, so repeated-run eval results can be compared
without pretending a single number is exact. Week 2 adds the comparison
layer: paired comparisons between systems, variance decomposition, and
cost-adjusted success, over runs files validated against
docs/runs-format.md. The per-trial front end (docs/trials-format.md)
accepts one row per trial with several systems in a single file and
aggregates it into the same counts.
"""

from .compare import (
    ComparisonResult,
    CostResult,
    DecompositionResult,
    cost_adjusted_success,
    paired_comparison,
    variance_decomposition,
)
from .estimators import (
    mean_pass_at_k,
    mean_pass_pow_k,
    pass_at_k,
    pass_pow_k,
)
from .intervals import bootstrap_mean_interval, wilson_interval
from .runs import RunRecord, RunsFormatError, load_runs
from .trials import (
    TrialRecord,
    TrialsFormatError,
    aggregate_trials,
    load_trials,
)

__version__ = "0.1.0"

__all__ = [
    "pass_at_k",
    "pass_pow_k",
    "mean_pass_at_k",
    "mean_pass_pow_k",
    "wilson_interval",
    "bootstrap_mean_interval",
    "RunRecord",
    "RunsFormatError",
    "load_runs",
    "TrialRecord",
    "TrialsFormatError",
    "load_trials",
    "aggregate_trials",
    "paired_comparison",
    "variance_decomposition",
    "cost_adjusted_success",
    "ComparisonResult",
    "DecompositionResult",
    "CostResult",
    "__version__",
]
