"""Statistical significance of Sharpe ratios under non-normality and multiple testing.

* Probabilistic Sharpe Ratio (PSR) — Bailey & López de Prado (2012), "The Sharpe Ratio
  Efficient Frontier", J. of Risk 15(2).
* Deflated Sharpe Ratio (DSR) — Bailey & López de Prado (2014), "The Deflated Sharpe
  Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality",
  J. of Portfolio Management 40(5).

All Sharpe ratios here are PER-PERIOD (not annualised), as in the papers.
Uses only the standard library ``statistics.NormalDist`` (no SciPy dependency).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np
import pandas as pd

EULER_GAMMA = 0.5772156649015329
_N = NormalDist()


@dataclass(frozen=True)
class SharpeSignificance:
    sharpe: float | None  # per-period
    psr: float | None  # P(true SR > benchmark SR)
    benchmark_sharpe: float
    n_obs: int
    skew: float | None
    kurtosis: float | None  # NON-excess (normal = 3)
    note: str = ""


def _moments(r: np.ndarray) -> tuple[float, float, float]:
    sd = r.std(ddof=1)
    s = pd.Series(r)
    return float(r.mean() / sd), float(s.skew()), float(s.kurt() + 3.0)


def probabilistic_sharpe_ratio(
    returns: pd.Series | np.ndarray, benchmark_sharpe: float = 0.0, *, min_obs: int = 30
) -> SharpeSignificance:
    """PSR(SR*) = Φ((SR̂ − SR*)·√(T−1) / √(1 − γ3·SR̂ + (γ4 − 1)/4·SR̂²))."""
    r = np.asarray(pd.Series(returns).dropna(), dtype=float)
    t = len(r)
    if t < min_obs:
        return SharpeSignificance(
            None,
            None,
            benchmark_sharpe,
            t,
            None,
            None,
            f"Needs >= {min_obs} observations (have {t}).",
        )
    if r.std(ddof=1) <= 1e-15:
        return SharpeSignificance(
            None, None, benchmark_sharpe, t, None, None, "Zero volatility; Sharpe undefined."
        )
    sr, g3, g4 = _moments(r)
    denom = 1.0 - g3 * sr + (g4 - 1.0) / 4.0 * sr**2
    if denom <= 0:
        return SharpeSignificance(
            sr,
            None,
            benchmark_sharpe,
            t,
            g3,
            g4,
            "Non-positive variance term (extreme higher moments).",
        )
    z = (sr - benchmark_sharpe) * math.sqrt(t - 1) / math.sqrt(denom)
    return SharpeSignificance(sr, _N.cdf(z), benchmark_sharpe, t, g3, g4)


def expected_max_sharpe(trial_sharpes: Sequence[float]) -> float:
    """E[max SR] over N independent trials with true SR = 0 (False Strategy Theorem).

    SR0 = √V[SR_n] · ((1 − γ)·Φ⁻¹(1 − 1/N) + γ·Φ⁻¹(1 − 1/(N·e))).
    Returns 0.0 when N < 2 (no selection, no deflation).
    """
    s = np.asarray([x for x in trial_sharpes if x is not None and np.isfinite(x)], dtype=float)
    n = len(s)
    if n < 2:
        return 0.0
    sd = float(s.std(ddof=1))
    return sd * (
        (1 - EULER_GAMMA) * _N.inv_cdf(1 - 1 / n) + EULER_GAMMA * _N.inv_cdf(1 - 1 / (n * math.e))
    )


def deflated_sharpe_ratio(
    returns: pd.Series | np.ndarray, trial_sharpes: Sequence[float], *, min_obs: int = 30
) -> SharpeSignificance:
    """DSR = PSR evaluated at the expected maximum Sharpe of ``len(trial_sharpes)`` trials.

    ``trial_sharpes`` must contain the PER-PERIOD Sharpe of EVERY variant tried on the
    same data (including the one being assessed). With fewer than 2 trials the DSR equals
    PSR(0) and the note says so.
    """
    sr0 = expected_max_sharpe(trial_sharpes)
    out = probabilistic_sharpe_ratio(returns, sr0, min_obs=min_obs)
    n = len([x for x in trial_sharpes if x is not None and np.isfinite(x)])
    note = out.note or (
        f"Deflated for {n} trials (SR0={sr0:.4f}/period)."
        if n >= 2
        else "Single trial: DSR = PSR(0); no multiple-testing correction applied."
    )
    return SharpeSignificance(out.sharpe, out.psr, sr0, out.n_obs, out.skew, out.kurtosis, note)
