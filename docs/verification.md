# Verification and reproducibility

This release has developer-run tests. No external reviewer has signed off. Re-run the checks after changing the code, a numerical dependency, a protocol or a decision threshold.

## Rebuild and test the wheel

From a fresh copy of the source distribution, create an isolated Python 3.12 environment. The constraints match the reference run on Linux x86-64. `validation/runtime-min.txt` and `validation/runtime-newest.txt` hold the oldest and newest NumPy and SciPy pairs that CI also tests. These are version pins, without file hashes.

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -c validation/test-constraints.txt ".[test,quality]"
python -m build
python -m pip install --force-reinstall --no-deps dist/*.whl
python -m pip check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m coverage run -m pytest -q
python -m coverage report
python examples/individual.py
seqnof1 demo
python examples/population.py
python validation/reference.py > reproduced.json
python validation/compare_reference.py reproduced.json
python validation/missing_nights.py --paths 200000
ruff check .
ruff format --check .
mypy src
bandit -r src
twine check --strict dist/*
check-wheel-contents dist/*.whl
(for f in validation/*runtime*.txt; do pip-audit --strict --no-deps --disable-pip -r "$f" || exit 1; done)
```

The last line runs in a subshell that exits with status 1 at the first advisory. Check `echo $?` after it, or run the whole block with `set -e`. In PowerShell activate with `.venv\Scripts\Activate.ps1`, supply the wheel path explicitly and set environment variables via `$env:OPENBLAS_NUM_THREADS = "1"`. The CI workflow uses read-only repository permissions, pinned action revisions and fresh wheel installations. A local run does not prove that hosted CI has executed.

`validation/missing_nights.py` runs 40,000 paths per cell by default (a few seconds) and exits 1 if any error rate exceeds the no-missing baseline by more than two Monte Carlo SEs. CI uses `--paths 200000` (roughly 10 to 20 s, depending on the machine), which flags the earlier mean-of-pairs widening rule, though only by about 0.1 percentage points over the limit in the worst cells. The 3,000-path run in the pytest suite is only a smoke test and would not catch that.

`validation/compare_reference.py` compares a fresh reference run with `validation/reference.json`. It ignores the recorded Python version, because the CI and reference runs install the same package pins. Floats match at relative tolerance 1e-9 and everything else exactly. It exits 1 and lists the differences otherwise.

## Release checklist

Review these together before tagging. State results from hosted CI and from developer machines separately.

- Package version: set once in `src/seqnof1/__init__.py` (`pyproject.toml` reads it). Check that `CITATION.cff`, the install line in `docs/api.md`, the changelog and the report show the same version.
- Test count and date of the run.
- Environment matrix: Python, NumPy and SciPy versions (3.11 with the oldest pair, 3.12 with the reference pair, 3.13 with the newest pair).
- Coverage against the 95% gate.
- Reference results: rerun, `compare_reference.py` passes, report in step.
- Hosted-CI status of the commit to be tagged.

## Acceptance criteria

- Tests of the public monitor verify chunked updates against one replay, failed updates leaving the state unchanged, accepted and rejected input types, copy and pickle round trips and JSON records.
- All tests must pass with warnings treated as errors. The combined statement and branch gate is 95%. The strict mypy configuration treats untyped SciPy imports as an external boundary. The `seqnof1` command (`diary.py`, `cli.py`) is part of the package, so it is under the same gates.
- Fixed-look probabilities must agree with closed-form Gaussian calculations at absolute tolerance 2 × 10⁻¹⁴. A separate adaptive quadrature calculation checks two-look total spending to 3 × 10⁻¹³.
- The 16- versus 26-node quadrature comparison uses absolute tolerances of 5 × 10⁻¹⁰ for z values and 3 × 10⁻¹¹ for first-stop probabilities, on selected schedules up to 110 cycles. These are regression tolerances on tested cases.
- All 128 binary paths in the seven-person population example must agree with the fixed design. All 729 six-person paths over success, non-target and inconclusive outcomes must give the stated hard-cap power when probability-weighted.
- `validation/reference.py` simulates 250,000 trials per setting with independent Gaussian errors for each occasion, randomized treatment order and separately implemented decision logic. It reads the calibrated critical values from the package. The ten settings include both superiority margins, two null scenarios, two positive effects, a longer equivalence design and three futility scenarios. The additional running-SD calculation isolates a variance change.
- For a probability p from integration and R repetitions, the comparison threshold is `6*sqrt(p*(1-p)/R) + 6/R`. For mean duration it is `3*N/sqrt(R)`. These are deliberately broad numerical checks for stochastic tests. Very rare error probabilities require other methods.
- The independent checks of critical values come from marginal and two-look integration, plus refinement and comparison with the article. No independent reproduction in the authors' R environment was performed.

## Limits of verification

| Risk | What remains to be checked for a real protocol |
|---|---|
| Carryover, time trends, within-cycle dependence, serial correlation | Establish washout and assess plausibility of the Gaussian innovation law. A change in covariance invalidates the supplied calibration. |
| Estimated SD or changing variance | Stress-test plausible true SDs with `simulate(true_sigma=...)`. The model does not propagate external SD uncertainty. |
| Decision bias and selection | Evaluate the complete decision matrix, including inconclusive results. Check realized information times against the planned schedule. |
| Population null | Specify class-specific effects and plausible heterogeneity. The worst-case mixture bound holds only for fixed class-conditional laws. |
| Missing and late data | The package cannot identify absent cycle IDs, repeated submissions or informative completion order. Validate identifiers and ordering upstream. |
| Multiple claims | One prespecified population target is supported. Extra endpoints, multiple targets or repeated redesign require additional error control. |
| Operational controls | External versioning, access control, source-data retention, signatures and independent review are outside this library. |

Static scans and dependency advisories reflect particular versions and a point in time. They do not establish absence of vulnerabilities. The library itself does not fetch inputs, send data, access external services or write records. The caller controls storage and provenance.

## Files to review

| File | Purpose |
|---|---|
| [API guide](api.md) | Input conventions, fields, state changes and error handling |
| [Statistical methods](methods.md) | Model, derivations, assumptions, discrepancies and provenance |
| [Deep sleep guide](deep-sleep.md) | Plan, log and evaluate a weekly crossover |
| [Diary module](../src/seqnof1/diary.py) and [command line](../src/seqnof1/cli.py) | Code behind the sleep guide and `seqnof1 demo` |
| [Individual example](../examples/individual.py) | Ordered streaming, decision history and power |
| [Population example](../examples/population.py) | Mixture correction, enrollment and curtailment |
| [Independent simulation](../validation/reference.py) | Occasion-level Monte Carlo checks |
| [Missing-night check](../validation/missing_nights.py) | Error rates of the sleep example with missing scored nights |
| [Verification report](../validation/report.md) | Test matrix, simulation outcomes and interpretation |
| [Reference results](../validation/reference.json) | Parameters, seeds, numerical results and simulation errors |

The source distribution includes tests, a CI workflow, the full license and citation metadata.
