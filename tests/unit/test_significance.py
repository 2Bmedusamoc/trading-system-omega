import numpy as np
import pytest

from trading_system.analytics import (
    deflated_sharpe_ratio,
    expected_max_sharpe,
    probabilistic_sharpe_ratio,
)
from trading_system.experiments import purged_kfold_splits


def test_psr_half_at_own_sharpe():
    r = np.random.default_rng(0).normal(0.001, 0.01, 500)
    sr = r.mean() / r.std(ddof=1)
    assert probabilistic_sharpe_ratio(r, sr).psr == pytest.approx(0.5)


def test_psr_insufficient_sample():
    out = probabilistic_sharpe_ratio(np.ones(5) * 0.01)
    assert out.psr is None and out.note


def test_expected_max_sharpe_grows_with_trials():
    rng = np.random.default_rng(1)
    s = rng.normal(0, 0.03, 1000)
    assert expected_max_sharpe(s[:1]) == 0.0
    assert expected_max_sharpe(s[:10]) < expected_max_sharpe(s[:1000])


def test_dsr_deflates_best_of_many_noise_strategies():
    rng = np.random.default_rng(0)
    trials = rng.normal(0, 0.01, (100, 1000))
    srs = trials.mean(1) / trials.std(1, ddof=1)
    best = trials[srs.argmax()]
    psr = probabilistic_sharpe_ratio(best).psr
    dsr = deflated_sharpe_ratio(best, list(srs)).psr
    assert psr > 0.99  # naive test looks "significant"
    assert dsr < 0.95  # after accounting for 100 trials it is not


def test_purged_kfold():
    splits = purged_kfold_splits(100, 5, label_horizon=5, embargo=3)
    assert len(splits) == 5
    for train, test in splits:
        assert not set(train) & set(test)
        # no training label window [i, i+4] overlaps the test block
        assert not any((i + 4 >= test[0]) and (i <= test[-1] + 4) for i in train)
    train1, test1 = splits[1]
    after = train1[train1 > test1[-1]]
    assert after.min() >= test1[-1] + 3 + 5  # embargo + horizon gap
    with pytest.raises(ValueError):
        purged_kfold_splits(10, 1)
