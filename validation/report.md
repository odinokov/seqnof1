# seqnof1 0.1.0 | Verification report

**13 December 2026 · Linux x86-64 · Developer verification**

Every result here comes from one developer machine (Linux x86-64, WSL2). The GitHub workflow (`.github/workflows/ci.yml`) runs the tests, the examples, the linters, the reference comparison, the missing-night simulation, the build checks and the dependency audit on every push and pull request; its results are on GitHub.

The built wheel passed 245 tests in each of three isolated environments, with no skips or expected failures. The package monitors one stream of paired differences with `monitor` and `Monitor`, and ships the `seqnof1` command for weekly on/off self-experiments. Independent statistical sign-off, prospective clinical validation, and a matching execution of the original R code remain outside this verification.

## Findings that affect protocol design

| Question | Evidence | Implementation decision |
|---|---|---|
| Can seven cycles establish equivalence in the first example? | The narrowest half-width is 3.345 against a margin of 2.1. | Equivalence is impossible with the specified σ. The design reports an empty list of eligible looks. |
| Can a running sample SD replace the known SD? | At τ = Δ = 2.1, the seven-cycle B declaration rate was 5.0312% with the specified SD and 17.6328% with a running SD in 250,000 simulations. | Only the specified-SD rule is available for monitoring. The variance substitution is a sensitivity experiment. |
| Should W itself reject? | With M* = 7 and conditional null 0.46, at least five successes gives 16.63% size. At least six gives 4.02%. | The package follows equation 9 and rejects strictly above W. |
| Does the average enrollment give the planned power? | With 60% conclusiveness and event probabilities 0.46 and 0.93, a cap of 12 gives 72.54% power. Unlimited accrual to seven conclusive trials gives 91.87%. | Report power at the cap. A budget of 17 gives at least 95% probability of obtaining seven conclusive trials before curtailment. |

## Installed-wheel matrix

The matrix mirrors the CI workflow. Each row is a fresh virtual environment. It installed the pinned NumPy and SciPy pair from `validation/runtime-*.txt` as constraints, plus pytest, coverage and pandas, then the built wheel. `pip check` reported no conflicts in any environment. Tests ran from the source checkout with coverage, and imports resolved to the installed wheel. Both examples ran in every environment, and `seqnof1 demo` run from the installed wheel printed the same text in every environment.

| Python | Constraints | NumPy | SciPy | pandas | Tests | Coverage |
|---|---|---|---|---|---:|---:|
| 3.11.15 | `runtime-min.txt` | 1.26.4 | 1.12.0 | 2.2.3 | 245 | 99.24% |
| 3.12.3 | `runtime-constraints.txt` | 2.3.5 | 1.17.0 | 3.1.2 | 245 | 99.24% |
| 3.13.13 | `runtime-newest.txt` | 2.5.5 | 1.18.1 | 3.1.2 | 245 | 99.24% |

Coverage is the same in all three rows: 1,017 of 1,021 statements and 294 of 300 branches (the combined statement and branch figure, against the 95% gate). No source lines were excluded. The four uncovered statements are the `if __name__ == "__main__"` call in `cli.py`, two lines in `diary.py` (a calendar cycle that is neither AB nor BA, and the note that no look can establish equivalence) and one line in `performance.py` that raises an arithmetic error for loss of integration mass.

## Statistical checks

The article is [Jiang, Arnold and Betensky (2025)](https://doi.org/10.1002/sim.70177). The [authors' R implementation](https://github.com/jj113/nof1/tree/84b0f6b3d95382a4716ef18a1f7011fcd1fa4421) was inspected. The approximate cycle planner reproduced the two sample-size pairs, 7 and 52, then 10 and 3. The calibrated z values for the first two looks of the seven-cycle design were 3.485460 and 2.785458. The published illustrative data give a mean of 8 and continued monitoring after three cycles.

A separate simulation generated two independent occasion errors and randomized order per cycle, then evaluated the stopping rules using separate decision code. It used the package's calibrated boundaries. Ten scenarios with 250,000 repetitions each gave 2.5 million trajectories. The largest absolute discrepancy across 50 terminal probabilities was 0.001008, or 0.101 percentage points. A fresh run of `validation/reference.py` reproduced the saved JSON byte for byte in the reference environment. The simulation does not independently establish the correctness of the calibrated boundaries. Those were checked using closed forms, adaptive two-look quadrature, convergence tests and the published example.

| Maximum cycles | σ | Δ = Δ₀ | τ | Event | Integrated | Simulated |
|---:|---:|---:|---:|---|---:|---:|
| 7 | 3.54 | 2.1 | 2.1 | B | 0.050000 | 0.050312 |
| 7 | 3.54 | 2.1 | 6.9 | B | 0.799258 | 0.798940 |
| 52 | 3.54 | 2.1 | 0 | Equivalence | 0.800503 | 0.801496 |
| 10 | 4.2 | 11.1 | 11.1 | B | 0.050000 | 0.050068 |
| 10 | 4.2 | 11.1 | 15.89 | B | 0.800640 | 0.801156 |

The table uses directional alpha 0.05 and no futility. With gamma 0.2 and a future mean of zero, the corresponding superiority powers at 6.9 and 15.89 fell to 0.0176 and 0.3557. Check the assumed future effect and achieved power before using futility. The R simulations use different statistical assumptions and their table entries are not reproduction targets.

Population decisions agreed with the fixed test on every one of 128 binary outcome paths. A second calculation enumerated 729 three-outcome paths to verify power at a hard enrollment cap. The worst-case null calculation was checked against a simplex grid for every supported population target.

## Engineering checks

- `validation/missing_nights.py` ran at the CI size, 200,000 paths per cell (roughly 10 to 20 s, depending on the machine), and its summary line reported all listed missing-night patterns at or below the no-missing baseline plus two Monte Carlo standard errors. The cross-check against `diary.decide()` agreed on all 1,800 paths. It covers only the listed patterns.
- Ruff lint and formatting and strict mypy on the eight source modules passed. Untyped SciPy is treated as an external interface by mypy.
- Bandit reported zero findings in the package. pip-audit found no known vulnerabilities in the three pinned runtime dependency sets (`runtime-constraints.txt`, `runtime-min.txt` and `runtime-newest.txt`) on 13 December 2026. Advisory coverage can change. The scan excludes optional developer and CI tools.
- Both distributions passed strict Twine metadata checks. The wheel passed check-wheel-contents. The wheel digest depends on the build conditions, not only on the source. Building from a fresh `git archive` extraction with `python -m build --wheel` (build 1.6.1, isolated build with setuptools 84.2.1) and `SOURCE_DATE_EPOCH=1797033600` gave `3e65faef07c15580173a12d39ae6378dbb087e2a5cd3c27120b755bda0bed97a` when the archive was extracted under umask 0002 and `77029f6ad0b15174e3d24a36a22e44826ff1fbab11a3a948ae71ac641540fdd8` under umask 022. A different umask (file modes) or build-tool version gives a different digest.
- The source archive contains a CI workflow, acceptance criteria, seeds, numerical results, test constraints, versioned runtime dependency lists and examples. The workflow is `.github/workflows/ci.yml`.

## Review boundary

The inference assumes independent Gaussian paired differences and prespecified margins, variance, analyses and endpoints. Data-dependent redesign, informative dropout, carryover, serial dependence, unknown variance, outcome-dependent completion order and multiplicity across targets need separate evaluation. The population sensitivity bound assumes fixed class-conditional decision probabilities. The JSON report supports replay and does not authenticate records.

For the full specification, inspect `docs/methods.md`, `docs/verification.md` and `validation/reference.json` in the source archive. This software is distributed under GPL-2.0-only.
