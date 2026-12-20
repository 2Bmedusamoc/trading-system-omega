"""Yahoo Finance daily history via the ``yfinance`` package (optional extra ``data``).

Licence notes (see docs/THIRD_PARTY_AUDIT.md): yfinance is Apache-2.0; the DATA is
subject to Yahoo's terms — personal / research use only, no redistribution. Prices are
requested with ``auto_adjust=True`` (split- and dividend-adjusted OHLC), so returns
include dividends. Volumes are as reported.
"""

from __future__ import annotations

import contextlib

from trading_system.core.errors import OmegaError
from trading_system.data.providers.base import DownloadResult, register, to_canonical

LICENSE_NOTE = "Yahoo Finance via yfinance — personal/research use only, no redistribution"


@register("yahoo")
def _factory():
    try:
        import yfinance as yf
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise OmegaError(
            "The 'yahoo' provider needs the optional dependency: uv sync --extra data"
        ) from exc

    def fetch(ticker: str, start: str | None, end: str | None) -> DownloadResult:
        t = yf.Ticker(ticker)
        raw = t.history(
            start=start, end=end, interval="1d", auto_adjust=True, actions=False, raise_errors=False
        )
        if raw is None or raw.empty:
            raise OmegaError(f"No data returned for '{ticker}' (check the symbol / network)")
        currency = "unknown"
        with contextlib.suppress(Exception):  # metadata is best effort
            currency = (t.history_metadata or {}).get("currency", "unknown")
        return DownloadResult(
            ticker=ticker,
            data=to_canonical(raw),
            source="yahoo/yfinance",
            adjustment="split_dividend",
            data_license=LICENSE_NOTE,
            currency=currency,
            notes=["auto_adjust=True: OHLC adjusted for splits and dividends"],
        )

    return fetch
