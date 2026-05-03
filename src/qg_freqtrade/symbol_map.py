"""Maps freqtrade pair notation to QuantGist currencies and symbols.

freqtrade uses slash notation: "EUR/USD", "BTC/USDT", "XAU/USD".
QuantGist uses currency codes to tag events: "EUR", "USD", "GBP", etc.

A pair is affected by an event when the event's currency matches any
currency in the pair's affected-currency list.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Pair -> list of currency codes that produce events affecting this pair.
# Format: "BASE/QUOTE" → ["CCY1", "CCY2", ...]
# ---------------------------------------------------------------------------
PAIR_CURRENCY_MAP: dict[str, list[str]] = {
    # --- Major forex pairs ---
    "EUR/USD": ["EUR", "USD"],
    "GBP/USD": ["GBP", "USD"],
    "USD/JPY": ["USD", "JPY"],
    "USD/CHF": ["USD", "CHF"],
    "USD/CAD": ["USD", "CAD"],
    "AUD/USD": ["AUD", "USD"],
    "NZD/USD": ["NZD", "USD"],
    # --- Minor forex pairs ---
    "EUR/GBP": ["EUR", "GBP"],
    "EUR/JPY": ["EUR", "JPY"],
    "EUR/CHF": ["EUR", "CHF"],
    "EUR/CAD": ["EUR", "CAD"],
    "EUR/AUD": ["EUR", "AUD"],
    "GBP/JPY": ["GBP", "JPY"],
    "GBP/CHF": ["GBP", "CHF"],
    "GBP/CAD": ["GBP", "CAD"],
    "GBP/AUD": ["GBP", "AUD"],
    "AUD/JPY": ["AUD", "JPY"],
    "AUD/CHF": ["AUD", "CHF"],
    "AUD/CAD": ["AUD", "CAD"],
    "AUD/NZD": ["AUD", "NZD"],
    "NZD/JPY": ["NZD", "JPY"],
    "CAD/JPY": ["CAD", "JPY"],
    "CHF/JPY": ["CHF", "JPY"],
    # --- Metals (USD-denominated, driven mainly by USD macro events) ---
    "XAU/USD": ["USD"],   # Gold — most sensitive to NFP, CPI, FOMC
    "XAG/USD": ["USD"],   # Silver
    "XPT/USD": ["USD"],   # Platinum
    "XPD/USD": ["USD"],   # Palladium
    # --- Crypto (USDT/BUSD quote) — driven by broad USD risk sentiment ---
    "BTC/USDT": ["USD"],
    "ETH/USDT": ["USD"],
    "BNB/USDT": ["USD"],
    "SOL/USDT": ["USD"],
    "XRP/USDT": ["USD"],
    "ADA/USDT": ["USD"],
    "BTC/BUSD": ["USD"],
    "ETH/BUSD": ["USD"],
    # --- Crypto vs BTC (less macro-driven, but still correlated) ---
    "ETH/BTC": [],         # Ratio pair — minimal macro exposure
    # --- Indices (mapped to their home-market currency) ---
    "US30/USD": ["USD"],   # Dow Jones
    "SPX500/USD": ["USD"], # S&P 500
    "NAS100/USD": ["USD"], # Nasdaq
    "UK100/GBP": ["GBP"],  # FTSE 100
    "GER40/EUR": ["EUR"],  # DAX
    "FRA40/EUR": ["EUR"],  # CAC 40
    "JPN225/JPY": ["JPY"], # Nikkei 225
    "AUS200/AUD": ["AUD"], # ASX 200
    # --- Oil (USD-denominated, driven by USD and supply/demand events) ---
    "USOIL/USD": ["USD"],
    "UKOIL/USD": ["USD"],
    "WTI/USD": ["USD"],
}

# QuantGist symbol override: some pairs map to a specific QuantGist symbol
# rather than relying on currency filtering alone.  Used for direct symbol
# lookups when the API supports it.
PAIR_SYMBOL_MAP: dict[str, str] = {
    "XAU/USD": "XAUUSD",
    "XAG/USD": "XAGUSD",
    "EUR/USD": "EURUSD",
    "GBP/USD": "GBPUSD",
    "USD/JPY": "USDJPY",
    "USD/CHF": "USDCHF",
    "USD/CAD": "USDCAD",
    "AUD/USD": "AUDUSD",
    "NZD/USD": "NZDUSD",
}


def get_affected_currencies(pair: str) -> list[str]:
    """Return the list of currencies whose macro events can affect ``pair``.

    Looks up ``PAIR_CURRENCY_MAP`` first.  If the pair is not listed, it
    falls back to splitting on ``/`` and using the base and quote as
    currency codes (works for most standard forex pairs).

    Args:
        pair: freqtrade pair notation, e.g. ``"EUR/USD"`` or ``"BTC/USDT"``.

    Returns:
        List of currency strings, e.g. ``["EUR", "USD"]``.
        Returns an empty list when no mapping is found and the pair cannot
        be auto-inferred.
    """
    if pair in PAIR_CURRENCY_MAP:
        return PAIR_CURRENCY_MAP[pair]

    # Graceful fallback: split and strip common stablecoin suffixes
    if "/" in pair:
        base, quote = pair.split("/", 1)
        # Treat USDT/BUSD/USDC as USD for macro purposes
        _stablecoins = {"USDT", "BUSD", "USDC", "DAI", "TUSD"}
        currencies: list[str] = []
        if base not in _stablecoins:
            currencies.append(base)
        if quote not in _stablecoins:
            currencies.append(quote)
        elif "USD" not in currencies:
            currencies.append("USD")
        return currencies

    return []


def get_quantgist_symbol(pair: str) -> str | None:
    """Return the QuantGist symbol string for a freqtrade pair, if available.

    Args:
        pair: freqtrade pair notation, e.g. ``"XAU/USD"``.

    Returns:
        QuantGist symbol string (e.g. ``"XAUUSD"``) or ``None``.
    """
    return PAIR_SYMBOL_MAP.get(pair)
