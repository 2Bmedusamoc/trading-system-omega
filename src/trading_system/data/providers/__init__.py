"""Historical market-data providers (READ-ONLY downloads, run on the user's machine).

This is the ONLY package allowed to open network connections, and only to download
historical prices / rates. Nothing here can place orders or access accounts
(enforced by tests/unit/test_safety.py).

Data licences: data stays on the machine that downloaded it (``data/`` is
git-ignored) and is never redistributed; study exports contain derived results only.
"""

from trading_system.data.providers.base import PROVIDERS, DownloadResult, get_provider

__all__ = ["PROVIDERS", "DownloadResult", "get_provider"]
