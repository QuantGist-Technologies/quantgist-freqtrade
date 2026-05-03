# quantgist-freqtrade

QuantGist macro event protection plugin for freqtrade — automatically pause trading before high-impact releases like NFP, CPI, and rate decisions.

---

## Installation

```bash
pip install quantgist-freqtrade
```

Or with uv:
```bash
uv add quantgist-freqtrade
```

---

## Quick start

Add to your `config.json`:

```json
{
  "protections": [
    {
      "method": "QuantGistProtection",
      "api_key": "qg_live_your_key_here",
      "pause_minutes_before": 10,
      "pause_minutes_after": 5,
      "impact": "high"
    }
  ]
}
```

Get a free API key at [quantgist.com/signup](https://quantgist.com/signup) — 50 calls/day.

---

## How it works

1. freqtrade calls `global_stop()` and `stop_per_pair()` before each trading decision
2. `QuantGistProtection` checks the QuantGist API for upcoming high-impact events
3. If an event is within `pause_minutes_before` of release for a relevant currency, the pair is blocked
4. The block lifts `pause_minutes_after` minutes after release
5. Results are cached for 5 minutes to avoid API rate limits

---

## Configuration options

| Key | Default | Description |
|-----|---------|-------------|
| `api_key` | — | Your QuantGist API key (or set `QUANTGIST_API_KEY` env var) |
| `pause_minutes_before` | `10` | Minutes before event to pause trading |
| `pause_minutes_after` | `5` | Minutes after event to resume |
| `impact` | `"high"` | Minimum impact level: `"high"`, `"medium"`, or `"low"` |

---

## Supported pairs

The plugin maps freqtrade pair notation (e.g. `BTC/USDT`, `EUR/USD`) to QuantGist currencies:

| freqtrade pair | Affected by |
|----------------|-------------|
| `EUR/USD`, `EUR/GBP` | EUR, USD/GBP events |
| `GBP/USD`, `GBP/JPY` | GBP, USD/JPY events |
| `XAU/USD` | USD events (NFP, CPI, FOMC) |
| `BTC/USDT`, `ETH/USDT` | USD events (crypto-USD correlation) |
| `USD/JPY` | USD, JPY events |

---

## What if the API is down?

The plugin **fails open** — if the QuantGist API is unreachable, trading continues normally. A warning is logged.

---

## Running tests

```bash
uv run pytest tests/ -v
```

---

## License

MIT
