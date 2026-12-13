"""Repeated confidence intervals for sequential paired N-of-1 trials."""

from .design import Decision, TrialDesign
from .monitor import Look, Monitor, TrialResult, monitor, paired_differences, randomize_cycles
from .performance import (
    CycleCounts,
    CyclePlan,
    Performance,
    operating_characteristics,
    paper_cycles,
    plan_cycles,
    simulate,
)
from .population import (
    NullBound,
    PopulationDecision,
    PopulationDesign,
    PopulationRates,
    PopulationResult,
    Target,
    conditional_proportions,
    population_rates,
    worst_case_null,
)

__version__ = "0.1.0"
__all__ = [
    "CycleCounts",
    "CyclePlan",
    "Decision",
    "Look",
    "Monitor",
    "NullBound",
    "Performance",
    "PopulationDecision",
    "PopulationDesign",
    "PopulationRates",
    "PopulationResult",
    "Target",
    "TrialDesign",
    "TrialResult",
    "conditional_proportions",
    "monitor",
    "operating_characteristics",
    "paired_differences",
    "paper_cycles",
    "plan_cycles",
    "population_rates",
    "randomize_cycles",
    "simulate",
    "worst_case_null",
]
