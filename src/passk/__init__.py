"""passk: agent reliability statistics, honestly.

Computes pass@k and pass^k from per-problem success counts, with
confidence intervals, so repeated-run eval results can be compared
without pretending a single number is exact.
"""

from .estimators import (
    mean_pass_at_k,
    mean_pass_pow_k,
    pass_at_k,
    pass_pow_k,
)
from .intervals import bootstrap_mean_interval, wilson_interval

__version__ = "0.1.0"

__all__ = [
    "pass_at_k",
    "pass_pow_k",
    "mean_pass_at_k",
    "mean_pass_pow_k",
    "wilson_interval",
    "bootstrap_mean_interval",
    "__version__",
]
