"""QuantGist macro event protection plugin for freqtrade.

Install:
    pip install quantgist-freqtrade

Usage in config.json::

    "protections": [
        {
            "method": "QuantGistProtection",
            "api_key": "qg_live_...",
            "pause_minutes_before": 10,
            "pause_minutes_after": 5,
            "impact": "high"
        }
    ]

Then in your strategy::

    from qg_freqtrade import QuantGistProtection

    class MyStrategy(IStrategy):
        protections = [
            {
                "method": "QuantGistProtection",
                "api_key": "qg_live_...",
            }
        ]
"""

from qg_freqtrade.protection import QuantGistProtection

__all__ = ["QuantGistProtection"]
__version__ = "0.1.0"
