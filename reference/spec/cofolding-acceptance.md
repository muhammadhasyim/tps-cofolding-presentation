# Cofolding acceptance rules used in slides 54, 53 and 18b

Checked 2026-10-16 against `muhammadhasyim/tps-cofolding`, commit
`41997b43655024ee6b5dd549718d3c6e1c19cc7b` (main). The deck's original
`worktree-score-tempering-v2` reference was also located; the current main
documentation explicitly distinguishes the native Algorithm 18 kernel from
the older reverse-SDE temperature interpretation.

## Notation and scope

`X` denotes the extended denoising path, including its realized injected
noise. `P_0` is the unmodified sampler's law; `P_r` is a rung's modified law.
These are model sampling laws, not physical Boltzmann distributions.

`b_r = V_r/(k_B T)` is the dimensionless total bias. The code's `kbt` is
shared across rungs; it sets bias units and is not a model temperature input.
Each acceptance comparison uses the current bias at both old and new states.
The slides describe the standard unsteered local moves and whole-path swaps
at fixed model conditioning. Optional guided proposals, conditioning exchange,
and terminal-only reshoot variants are outside this explanation.

## OPES local move

For a proposal `q` reversible with respect to the rung's model law,

\[
P_r(X')q(X\mid X')=P_r(X)q(X'\mid X).
\]

Targeting `pi_r(X) proportional to P_r(X) exp[-b_r(X)]` therefore gives

\[
a_{\rm local}=\min\{1,\exp[-b_r(X')+b_r(X)]\}.
\]

For CV-only OPES, `b_r(X)=b_r(s(x_L))`. Bias changes acceptance; it does
not add an OPES force inside the denoiser in the mode shown.

Implementation: [OPES factor, lines 916-935](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/physics/bias/opes_gpu.py#L916-L935),
[local acceptance, lines 1020-1096](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/evaluation/tps/loop.py#L1020-L1096).

## What replica tempering changes

On each noisy Algorithm 18 step, the implemented law is

\[
\varepsilon_k\sim g_r=\mathcal N(m_r d_k,c_r^2\tau_k^2 I),
\qquad m_r=c_r^2\gamma_r-1.
\]

Here `gamma_r` is `score_scale`, `c_r` is `noise_scale`, and `d_k` uses
only the path prefix (normally the previous denoising velocity, carried
into the current frame). All rungs share the deterministic update, denoiser,
schedule, and step scale. The deterministic tail has no injected noise.
The slides use `m` for the mean-shift coefficient; the code calls it `s`,
which would conflict with the collective variable on the left column.

The relative law on the extended path is a product of Gaussian ratios:

\[
\ell_r(X)=\log\frac{P_0(X)}{P_r(X)}
=\sum_{k\text{ noisy}}\log\frac{g_0(\varepsilon_k\mid X_{<k})}
                                      {g_r(\varepsilon_k\mid X_{<k})}.
\]

Writing `E=sum ||epsilon_k||^2/tau_k^2`,
`L=sum epsilon_k.d_k/tau_k^2`, `Q=sum ||d_k||^2/tau_k^2`, and
`D=sum D_k` over noisy steps gives the code's exact rescore:

\[
\ell_r=D\log c_r+\tfrac12(c_r^{-2}-1)E
       -\frac{m_r}{c_r^2}L+\frac{m_r^2}{2c_r^2}Q.
\]

`E` here is a noise statistic, not a molecular potential energy.

Implementation: [Algorithm 18 step and prefix directions](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/backends/af3/step.py#L1-L30),
[sampling and stored statistics](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/backends/af3/step.py#L125-L215),
[Gaussian log-weight expansion](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/physics/tilt.py#L212-L230).

The [native-sampler chapter](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/docs/thermal_tempering.md#12-algorithm-18-the-same-knobs-on-the-native-sampler)
explains why the score-tilt knob generally has mode-dependent fluctuation
temperatures. Its pure-noise preset has a relative harmonic variance law;
neither justifies presenting all rungs as physical temperatures or replacing
the path ratio with a physical-energy difference.

## Whole-path exchange, then the composite ensemble

Before adding OPES, the swap ratio is

\[
R_{ij}=\frac{P_i(X_j)P_j(X_i)}{P_i(X_i)P_j(X_j)},\qquad
\log R_{ij}=\ell_i(X_i)+\ell_j(X_j)-\ell_i(X_j)-\ell_j(X_i).
\]

The common reference `P_0` cancels. For the composite target, define
`Phi_r=b_r+ell_r`; then `pi_r proportional to P_0 exp(-Phi_r)` and

\[
\log R_{ij}=\Phi_i(X_i)+\Phi_j(X_j)-\Phi_i(X_j)-\Phi_j(X_i),
\qquad a_{\rm swap}=\min\{1,e^{\log R_{ij}}\}.
\]

Thus the composite swap adds the bias contribution and the path-weight
contribution. The implemented swap exchanges complete paths, including
stored noise, and rescores `(E,L,Q,D)` without a denoiser call. Within each
rung, local proposals still cancel against `P_r`, so local acceptance uses
only its total bias difference. Optional OPES-MultiThermal is part of that
total bias, not an extra uncancelled model-density factor.

Reweighting a sample to the base model law uses `log w_r=Phi_r`.

Implementation: [path swap term](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/evaluation/tps/replica_exchange.py#L777-L801),
[bias plus path acceptance and whole-path exchange](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/evaluation/tps/replica_exchange.py#L1127-L1192),
[composite local bias factor](https://github.com/muhammadhasyim/tps-cofolding/blob/41997b43655024ee6b5dd549718d3c6e1c19cc7b/src/tps_cofolding/physics/bias/composite_kernel_expanded.py#L91-L109).

## Validation and figures

The imported implementation of `joint_tempering_log_weight_from_sums` was
checked against direct Gaussian log densities on 800 path/rung combinations
with prefix-dependent mean directions, including base, score-only,
noise-only and joint changes. Maximum discrepancy: `1.35e-14`.
Composite swaps were checked independently against the direct target-density
ratio (`2.56e-14` maximum discrepancy). A Gaussian pCN check verified the
bias-only local ratio (`4.11e-15` maximum discrepancy).

Both plots on slide 54 are native TikZ schematics, not simulation results.
The OPES plot uses a double well for the negative-log terminal marginal,
`f_0(s)=-log p_0(s)`. Three successive snapshots show 3, 7 and 16
illustrative equal-weight Gaussian deposits (bandwidth `0.23`). The lower
panel accumulates their kernels; each upper crimson curve is calculated
as `b_n=0.7 log(p_hat_n+0.008)+C`, with the normalized KDE and `Z=1`.
Kernels accumulate in the density estimator, rather than being added
directly as bias increments. Earlier bias curves appear dashed for comparison.
The final flatter landscape is calculated from `f_0+b_n` using the same
last KDE, with its minimum shifted to zero. All offsets are independent
of the CV and do not change the acceptance rule. These selected deposits
illustrate learning; they are not a simulated or measured trajectory.
Regenerate the native TikZ curves with `tools/make_opes_buildup.py`;
`figures/intro/opes/buildup.json` records all inputs and the snapshots.

This is a terminal probability landscape, not a molecular potential energy.
The replica plot
uses the same base double well and an illustrative flatter terminal
landscape, labeled `-log p_r(s)`. The sketch does not assert an exact
proportionality between the base and tempered terminal landscapes; the
actual marginal depends on the model and the noise/score settings.

The replica column introduces the base model, then the noise/score knobs,
then whole-path exchange, then its acceptance probability. Each step
reveals its corresponding equation: the implemented Gaussian law with
`m_r=c_r^2 gamma_r-1` substituted directly, the proposed pair exchange
`(X_i,X_j) -> (X_j,X_i)`, then the full-path probability ratio. A final reveal
replaces the pair of landscapes and prose with a four-rung ladder of
progressively flatter terminal landscapes, keeping the acceptance rule.
Neighbouring-rung swap arrows, colors and bottom-to-top ordering carry
forward to the composite-ensemble slide. The ladder illustrates a series
of tempered distributions, not an exact marginal scaling law. It shows the
direct ratio `P_i(X_j) P_j(X_i) / [P_i(X_i) P_j(X_j)]`, keeping the full
log-weight expansion in this reference and the backup algorithm.
The next slide introduces `ell_r` when combining path
weights with OPES. The previous toy trajectories and physical-temperature
swap formula remain unused. Reveal counts are twelve for slide 54 and six
for slide 53.
