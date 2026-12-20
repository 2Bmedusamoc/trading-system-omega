# Baseline study (synthetic data — code validation only)


## momentum_trend

### Walk-forward (fixed illustrative params, 252-bar test windows)

| fold | test_start | test_end | total_return | sharpe | max_drawdown | n_trades |
|---|---|---|---|---|---|---|
| 0 | 2015-12-29 | 2016-12-14 | -0.0272 | -0.503 | -0.049 | 2 |
| 1 | 2016-12-15 | 2017-12-01 | -0.1006 | -1.255 | -0.1223 | 3 |
| 2 | 2017-12-04 | 2018-11-20 | -0.218 | -1.5795 | -0.2472 | 8 |
| 3 | 2018-11-21 | 2019-11-07 | 0.0514 | 0.3773 | -0.1831 | 3 |

### Parameter sensitivity (dispersion, not selection)

| fast_window | slow_window | total_return | sharpe | max_drawdown | n_trades |
|---|---|---|---|---|---|
| 30 | 150 | -0.3376 | -0.5053 | -0.4353 | 26 |
| 30 | 200 | -0.2216 | -0.296 | -0.3222 | 22 |
| 30 | 250 | -0.2354 | -0.3252 | -0.3617 | 19 |
| 50 | 150 | -0.321 | -0.4743 | -0.3984 | 28 |
| 50 | 200 | -0.2172 | -0.2856 | -0.3473 | 16 |
| 50 | 250 | -0.2039 | -0.2643 | -0.3158 | 17 |
| 70 | 150 | -0.2009 | -0.2471 | -0.3336 | 20 |
| 70 | 200 | -0.059 | -0.0298 | -0.242 | 17 |
| 70 | 250 | -0.1596 | -0.1932 | -0.2817 | 15 |

### Cost stress

| index | costs x0 | costs x1 | costs x2 |
|---|---|---|---|
| total_return | -0.1842 | -0.2172 | -0.2488 |
| sharpe | -0.2271 | -0.2856 | -0.3438 |
| max_drawdown | -0.328 | -0.3473 | -0.3673 |

### Block-bootstrap Sharpe 95% CI: point -0.286, [-1.074, 0.596], P(Sharpe<=0)=0.70


## mean_reversion_zscore

### Walk-forward (fixed illustrative params, 252-bar test windows)

| fold | test_start | test_end | total_return | sharpe | max_drawdown | n_trades |
|---|---|---|---|---|---|---|
| 0 | 2015-12-29 | 2016-12-14 | 0.1009 | 0.9796 | -0.0609 | 5 |
| 1 | 2016-12-15 | 2017-12-01 | 0.1363 | 1.3564 | -0.0488 | 6 |
| 2 | 2017-12-04 | 2018-11-20 | 0.0971 | 0.9944 | -0.0576 | 6 |
| 3 | 2018-11-21 | 2019-11-07 | -0.0537 | -0.813 | -0.0874 | 2 |

### Parameter sensitivity (dispersion, not selection)

| window | entry_z | total_return | sharpe | max_drawdown | n_trades |
|---|---|---|---|---|---|
| 10 | -1.5 | -0.0655 | -0.0368 | -0.2536 | 67 |
| 10 | -2.0 | -0.0198 | -0.0025 | -0.1541 | 28 |
| 10 | -2.5 | 0.0 | n/a | 0.0 | 0 |
| 20 | -1.5 | 0.165 | 0.2793 | -0.2205 | 42 |
| 20 | -2.0 | 0.1955 | 0.3565 | -0.1755 | 28 |
| 20 | -2.5 | 0.0305 | 0.1134 | -0.1316 | 11 |
| 30 | -1.5 | 0.1818 | 0.312 | -0.2044 | 32 |
| 30 | -2.0 | 0.5154 | 0.8154 | -0.166 | 23 |
| 30 | -2.5 | 0.0692 | 0.203 | -0.1825 | 10 |

### Cost stress

| index | costs x0 | costs x1 | costs x2 |
|---|---|---|---|
| total_return | 0.2833 | 0.1955 | 0.114 |
| sharpe | 0.4808 | 0.3565 | 0.2337 |
| max_drawdown | -0.1713 | -0.1755 | -0.1797 |

### Block-bootstrap Sharpe 95% CI: point 0.356, [-0.477, 1.132], P(Sharpe<=0)=0.22
