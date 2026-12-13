# Statistical specification and traceability

## Scope

Jiang S, Arnold SE, Betensky RA. [Design and Analysis of N-Of-1 Trials That Incorporate Sequential Monitoring](https://doi.org/10.1002/sim.70177). Statistics in Medicine. 2025, 44, e70177. [Author manuscript](https://pmc.ncbi.nlm.nih.gov/articles/PMC12917751/).

The software implements a repeated two-treatment crossover with one observation per treatment per cycle. The scientific question for one person concerns a fixed mean effect. A separate design can test the proportion of the population with a specified declaration among conclusive trials.

| Source | Implementation | Principal check |
|---|---|---|
| Section 2, equations 1–3 | `paired_differences` and `TrialDesign.paired_sd` | Reversal of AB/BA, unsigned types and occasion-level simulation |
| Section 3, repeated intervals | `_numerics.boundaries` and `monitor` | Single-look Gaussian probabilities, two-look adaptive quadrature, seven-cycle replay |
| Section 3, design | `paper_cycles` and `plan_cycles` | Both published sample-size pairs and achieved power |
| Section 3, futility | `design.conditional` and `performance._cuts` | Conditional normal oracle and independent simulated paths |
| Section 4, equations 6–8 | `conditional_proportions` | Explicit selection weights and misclassification counterexample |
| Section 4, equation 9 | `PopulationDesign` | Exact tails, minimality and enumeration of all 128 paths at $`M^* = 7`$ |
| Extensions | `worst_case_null`, alternative-specific enrollment and hard-cap power | Simplex grid, binomial quantiles and ternary enumeration |

## Individual decisions and error interpretation

The additive person and cycle effects cancel in the paired difference. The model assumes no period effect, meaning no shift between the first and second week of a cycle. Order is drawn independently per cycle, so one trial can be unbalanced (the demo has 4 AB and 2 BA). A second-period shift δ then biases the mean B−A by δ(n_AB − n_BA)/n, which is δ/3 in the demo. Randomization keeps this bias zero on average over possible orders, not in every trial. For higher-is-better outcomes, define

```math
D_j=Y_{Bj}-Y_{Aj},\quad D_j\mid\tau\sim N(\tau,s^2),\quad s=\sqrt{2}\sigma.
```

Here σ is the residual SD per occasion. Conditional on a person, the differences are independent with constant variance. Between-person variation is separate. At cycle k the repeated limits are

```math
L_k=\bar D_k-z_k s/\sqrt{k},\qquad U_k=\bar D_k+z_k s/\sqrt{k}.
```

The first qualifying look stops the trial. Equivalence requires strict inclusion in the open equivalence interval. Each superiority threshold is inclusive. Indifference gaps can remain when Δ₀ is less than Δ. Failure to show superiority does not establish equivalence.

For the information fraction $`t=k/N`$ and directional budget $`a`$, the cumulative Lan–DeMets O'Brien–Fleming spending used by the one-sided `ldbounds` convention is

```math
g(t)=2\Phi\left(-\Phi^{-1}(1-a/2)/\sqrt{t}\right).
```

The default assigns $`a=\alpha`$ to each direction. A single upper crossing event under its boundary null has probability $`a`$ before competing decisions. The opposite tail has its own budget. An upper bound for either repeated limit missing the true effect is $`2a`$ by the union bound. The article's near-equal-margin argument approximates a two-direction error using a single tail. With small margins compared with the noise, the other tail can matter. Set `two_sided=True` to use $`a=\alpha/2`$ for joint coverage of at least $`1-\alpha`$ under the model, up to numerical error. This does not address multiplicity across different endpoints or individuals.

Let $`S_k=\sum_{j\le k}(D_j-\tau)/s`$. Then $`S_k-S_l`$ is independent normal with variance $`k-l`$. Each boundary solves the one-sided first-crossing equation for the previous surviving subprobability measure $`Q_l`$,

```math
\int\Phi\left(\frac{x-z_k\sqrt{k}}{\sqrt{k-l}}\right)dQ_l(x)=g(k/N)-g(l/N).
```

The first look uses the marginal quantile. At subsequent looks the algorithm convolves with the Gaussian innovation and retains the mass below the boundary. Composite Gauss–Legendre integration uses 16 nodes on each panel of width at most five in paired-SD sum units. The integration range extends to 11 marginal SDs. Marginal spending below $`10^{-20}`$ is handled with a log-scale quantile and omitted from the recursion. The excess probability is bounded by the sum of these tiny marginal probabilities. The supported range is 1–512 cycles. Tests compare 16 and 26 nodes per panel. Float64 quadrature does not provide certified relative error in extreme tails.

For operating characteristics the integration starts again with both directions, equivalence and optional futility active. The real line is partitioned at every decision boundary, with each absorbing mass computed from conditional normal CDF differences. Only continuation regions propagate. The engine checks conservation of total probability to $`10^{-8}`$ before normalizing integration roundoff. The descriptive sample mean at stopping can be biased by selection. The package provides no median-unbiased estimate or post-selection p-value.

## Conditional futility

At a nonfinal look let $`m=N-k`$ and let $`f`$ be the specified mean of future differences. The assumed conditional distribution of the final mean, ignoring future interim decisions, has mean $`c=(k\bar D_k+mf)/N`$ and SD $`v=s\sqrt m/N`$. Define $`w=z_Ns/\sqrt N`$, $`h=\Delta+w`$ and $`e=\Delta_0-w`$. The final-look probabilities are

```math
p_A=\Phi((-h-c)/v),\qquad p_B=\Phi((c-h)/v),
```

```math
p_E=\begin{cases}\Phi((e-c)/v)-\Phi((-e-c)/v)&e>0,\\0&e\le0.\end{cases}
```

If all three probabilities fall strictly below γ and no scientific decision has occurred, stop for futility. Zero disables this condition. These are probabilities at the final look, conditional on a fixed future effect assumption. They exclude paths that stop at intermediate looks. `operating_characteristics` accounts for intermediate decisions when estimating overall power.

The signs in the article's displayed equivalence calculation can yield a negative CDF difference for a positive margin. This implementation derives the probability from the ordered endpoints of the equivalence event. It also interprets the conditional outcomes as future final-look events, since the current interval is already known. The default future mean is zero, as implied by the displayed superiority equations. This choice can be very conservative. In the seven-cycle example γ = 0.2 and f = 0 reduce power at τ = 6.9 to about 1.76%. The authors' R futility calculations use a different working model. The published simulation tables should not be expected to match this implementation.

## Planning and the authors' implementation

`paper_cycles` uses the floor and inflation rule in the authors' [est_fun.R](https://github.com/jj113/nof1/blob/84b0f6b3d95382a4716ef18a1f7011fcd1fa4421/est_fun.R). For each gap $`d`$ and required one-sided power $`p`$, it computes $`b=\lfloor s^2(z_{1-\alpha}+z_p)^2/d^2\rfloor`$ and $`\lceil b\sqrt{z_{\mathrm{final}}(b+1)/z_{1-\alpha}}\rceil`$. The superiority gap is $`|\tau|-\Delta`$. For equivalence at zero, use gap Δ₀ and one-sided power $`(1+\mathrm{power}_E)/2`$. For b below two, the implementation floors the result at two scheduled cycles. `plan_cycles` searches the actual first-stop probabilities instead. Planning for superiority alone still allows competing equivalence decisions.

| Inputs | Approximate superiority cycles | Approximate equivalence cycles | Integrated joint target of 80% at both design points |
|---|---:|---:|---:|
| σ = 3.54, Δ = Δ₀ = 2.1, τ = 6.9 | 7 | 52 | 52 |
| σ = 4.2, Δ = Δ₀ = 11.1, τ = 15.89 | 10 | 3 | 10 |

Section 5.1 gives two-decimal critical values of 3.49 and 2.78. The calibrated values are 3.485460 and 2.785458. Using full precision changes the second reported lower limit by about 0.016 units and preserves the continuation decision.

Several choices in the [R simulations](https://github.com/jj113/nof1/tree/84b0f6b3d95382a4716ef18a1f7011fcd1fa4421) differ from the article's fixed-variance equations. The R scripts use the current sample SD of differences and construct a scaled vector from the final critical value. This package uses the model variance and solves each scheduled crossing directly. The validation script isolates the SD substitution while leaving the boundaries fixed. It does not claim an exact R replication. Simulated latent classes use signed effects $`-\mu,0,+\mu`$ and optional normal variation of SD ψ drawn once per participant. True class labels never enter the decision rule.

## Population selection and misclassification

Use latent classes A, equivalence and B with weights $`p_i`$. Let $`D_{ij}`$ denote the probability of a definitive declaration j given true class i, and $`c_i=\sum_jD_{ij}`$. Overall conclusiveness is $`c=\sum_i p_i c_i`$.

- Equations 6–8 give selected **true class** weights $`p_i c_i / c`$.
- The observed proportion of declarations j among conclusive trials is $`\sum_i p_i D_{ij}/c`$.

The quantities coincide only under additional conditions. Use the declared probability to calibrate the binomial observation process. When only the total latent prevalence of a target is constrained, the other class proportions are nuisance parameters. `worst_case_null` maximizes the conditional event probability over that simplex with the class-conditional laws fixed. The numerator and denominator are linear. Every interior ratio is a weighted average of vertex ratios with weights proportional to the denominators. It suffices to evaluate the pure non-target vertices and mixtures on the prevalence limit. Vertices with zero conclusiveness carry no denominator weight.

For example, with the seven-cycle design and class effects −6.9, 0 and 6.9, an equal mixture gives conditional B probability 0.5. The mixture (0, 2/3, 1/3) has the same latent B fraction and gives approximately 0.9916 among definitive declarations. True equivalence very rarely yields a definitive call in this design. Calibrating solely at an equal mixture would leave this part of the composite null unprotected. The bound depends on the assumed class-specific response distributions. It does not cover uncertainty in those distributions or finite simulation error.

## Binomial decision and enrollment

For a single prespecified target and conclusive count $`M^*`$, choose the smallest W giving $`P_0(Y>W)\le\alpha_2`$. Increase $`M^*`$ from one until $`P_a(Y>W)\ge 1-\beta_2`$. The search uses binomial survival probabilities, integer bisection in W and a consecutive search over $`M^*`$. Discreteness makes power nonmonotone in $`M^*`$.

Equation 9 puts W in the nonrejecting CDF. The prose describes stopping at W. This implementation rejects at **W + 1**. For rounded null and alternative values 0.46 and 0.93, $`M^* = 7`$ and W = 5. Requiring six successes gives size 0.04017. Requiring five gives 0.16629. Early non-rejection occurs only when the remaining slots cannot reach six. The curtailed and fixed-sample decisions agree path by path.

Participants must contribute independent, identically distributed outcomes in a prespecified order. Under overlapping recruitment, faster decisions may carry information about the endpoint. Use a fixed participant order and wait for the next unresolved person. Enumeration assumes this order. Cases with unobserved or informative dropout require a different model.

Before curtailment, the total sample needed to obtain $`M^*`$ conclusive trials has mean $`M^*/c`$. Rounding up that mean gives no assurance of attaining $`M^*`$. `enrollment_for` inverts $`P(\mathrm{Bin}(M,c)\ge M^*)`$ by bounded integer search. For a hard cap M, let $`K\sim\mathrm{Bin}(M,c)`$. The actual power averages $`P(\mathrm{Bin}(\min(K,M^*),p_a)>W)`$ over K. Here $`p_a`$ is the conditional recorded event probability. The calculation includes early success on incomplete paths.

## Sources and provenance

- [Primary article](https://doi.org/10.1002/sim.70177), sections 2–5.
- [Reference R repository](https://github.com/jj113/nof1/tree/84b0f6b3d95382a4716ef18a1f7011fcd1fa4421), including `est_fun.R`, `Pa_Pinconclu_est.R`, `single-person.R`, `multi-person.R` and both simulation notebooks. The authors' software was inspected, without executing an R comparison. No R code is bundled.
- [Lan–DeMets spending in ldbounds](https://rdrr.io/cran/ldbounds/src/R/alphas.R) and [ldBounds documentation](https://rdrr.io/cran/ldbounds/man/ldBounds.html).

The Python implementation and its extensions are independent of the article authors. The project uses GPL-2.0-only, consistent with the license text in the reference repository.
