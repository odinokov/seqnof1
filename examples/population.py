"""Plan one population test and replay an illustrative ordered cohort."""

from seqnof1 import (
    PopulationDesign,
    Target,
    TrialDesign,
    operating_characteristics,
    population_rates,
    worst_case_null,
)


def main() -> None:
    trial = TrialDesign(sigma=4.2, superiority=11.1, max_cycles=10)
    # Class order is always A, equivalence, B. The assumed effects are fixed.
    laws = [operating_characteristics(trial, tau=t) for t in (-15.89, 0, 15.89)]
    target = Target.B
    null = worst_case_null(1 / 3, laws, target=target)
    alt = population_rates((0, 0.3, 0.7), laws)
    plan = PopulationDesign(
        null=null.rate, alternative=alt.rate(target), target=target, conclusive_rate=alt.conclusive
    )
    print("Least favorable null", null)
    print("Alternative", alt)
    print("Conclusive trials and rejecting count", plan.m_star, plan.critical_successes)
    print("Size and power before enrollment cap", plan.size, plan.achieved_power)
    cap = plan.enrollment_for(0.95)
    print("Enrollment budget and capped power", cap, plan.power_at_cap(cap))
    # Pass the entire observed prefix to monitor() on each update.
    records = [("p01", "B"), ("p02", "inconclusive"), ("p03", "equivalent"), ("p04", "B")]
    print("Interim result", plan.monitor(records))


if __name__ == "__main__":
    main()
