"""Unit tests for QuantGistProtection.

All QuantGist API calls are mocked — no network required.
freqtrade is NOT required to run these tests; the protection module
provides stub types when freqtrade is absent.
"""

from __future__ import annotations

import sys
import types
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Inject minimal freqtrade stubs so the module loads without freqtrade
# ---------------------------------------------------------------------------

def _install_freqtrade_stubs() -> None:
    """Insert fake freqtrade modules into sys.modules before importing protection."""
    if "freqtrade" in sys.modules:
        return  # real freqtrade already installed — no stubs needed

    ft = types.ModuleType("freqtrade")
    ft_constants = types.ModuleType("freqtrade.constants")
    ft_constants.Config = dict  # type: ignore[attr-defined]

    ft_persistence = types.ModuleType("freqtrade.persistence")
    ft_persistence.Trade = object  # type: ignore[attr-defined]

    ft_plugins = types.ModuleType("freqtrade.plugins")
    ft_plugins_protections = types.ModuleType("freqtrade.plugins.protections")

    class _IProtection:
        has_global_stop: bool = True
        has_local_stop: bool = True

        def __init__(self, config, protection_config):
            pass

    from dataclasses import dataclass, field as dc_field

    @dataclass
    class _ProtectionReturn:
        stop: bool = False
        reason: str = ""
        until: datetime | None = None

    ft_plugins_protections.IProtection = _IProtection  # type: ignore[attr-defined]
    ft_plugins_protections.ProtectionReturn = _ProtectionReturn  # type: ignore[attr-defined]

    sys.modules["freqtrade"] = ft
    sys.modules["freqtrade.constants"] = ft_constants
    sys.modules["freqtrade.persistence"] = ft_persistence
    sys.modules["freqtrade.plugins"] = ft_plugins
    sys.modules["freqtrade.plugins.protections"] = ft_plugins_protections


_install_freqtrade_stubs()

from qg_freqtrade.protection import QuantGistProtection, _EventCache, _ensure_utc  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _make_event(
    title: str = "US Non-Farm Payrolls",
    currency: str = "USD",
    minutes_from_now: float = 15,
    impact: str = "high",
) -> MagicMock:
    event = MagicMock()
    event.title = title
    event.currency = currency
    event.impact = impact
    event.release_time = _utcnow() + timedelta(minutes=minutes_from_now)
    return event


def _make_protection(
    pause_before: int = 10,
    pause_after: int = 5,
    impact: str = "high",
) -> QuantGistProtection:
    config: dict = {}
    protection_config = {
        "api_key": "qg_live_testkey12345678901234567890123456",
        "pause_minutes_before": pause_before,
        "pause_minutes_after": pause_after,
        "impact": impact,
        "cache_ttl_seconds": 300,
    }
    return QuantGistProtection(config, protection_config)


# ---------------------------------------------------------------------------
# _EventCache tests
# ---------------------------------------------------------------------------

class TestEventCache:
    def test_initially_stale(self):
        cache = _EventCache(ttl_seconds=300)
        assert not cache.is_fresh(_utcnow())

    def test_fresh_after_update(self):
        cache = _EventCache(ttl_seconds=300)
        now = _utcnow()
        cache.update([], now)
        assert cache.is_fresh(now)

    def test_stale_after_ttl(self):
        cache = _EventCache(ttl_seconds=10)
        past = _utcnow() - timedelta(seconds=15)
        cache.update([], past)
        assert not cache.is_fresh(_utcnow())

    def test_stores_events(self):
        cache = _EventCache()
        events = [MagicMock(), MagicMock()]
        cache.update(events, _utcnow())
        assert cache.events == events


# ---------------------------------------------------------------------------
# global_stop tests
# ---------------------------------------------------------------------------

class TestGlobalStop:
    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_stops_when_event_within_window(self, MockClient):
        """global_stop returns True when an event is within pause_before window."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(minutes_from_now=5)  # 5 min away, window is 10
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.global_stop(_utcnow())

        assert result.stop is True
        assert "Non-Farm" in result.reason or "USD" in result.reason

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_no_stop_when_event_outside_window(self, MockClient):
        """global_stop returns False when event is beyond the pause window."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(minutes_from_now=30)  # 30 min away, window is 10
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.global_stop(_utcnow())

        assert result.stop is False

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_no_stop_when_no_events(self, MockClient):
        """global_stop returns False when API returns empty event list."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        mock_client.get_events.return_value = MagicMock(data=[])

        protection = _make_protection()
        result = protection.global_stop(_utcnow())

        assert result.stop is False

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_stops_when_event_just_released(self, MockClient):
        """global_stop returns True when event was released 3 min ago (within pause_after)."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(minutes_from_now=-3)  # 3 min ago, pause_after=5
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10, pause_after=5)
        result = protection.global_stop(_utcnow())

        assert result.stop is True

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_no_stop_after_post_event_window(self, MockClient):
        """global_stop returns False when the post-event pause has expired."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(minutes_from_now=-10)  # 10 min ago, pause_after=5
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10, pause_after=5)
        result = protection.global_stop(_utcnow())

        assert result.stop is False

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_fails_open_on_api_error(self, MockClient):
        """global_stop returns False (fail-open) when the API raises an exception."""
        from quantgist.exceptions import QuantGistError

        mock_client = MagicMock()
        MockClient.return_value = mock_client
        mock_client.get_events.side_effect = QuantGistError("timeout", status_code=None)

        protection = _make_protection()
        result = protection.global_stop(_utcnow())

        assert result.stop is False

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_uses_cached_events(self, MockClient):
        """API is only called once within the TTL window."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        mock_client.get_events.return_value = MagicMock(data=[])

        protection = _make_protection()
        now = _utcnow()

        protection.global_stop(now)
        protection.global_stop(now)  # second call — should use cache
        protection.global_stop(now)  # third call — still cached

        assert mock_client.get_events.call_count == 1

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_returns_until_datetime(self, MockClient):
        """global_stop sets the 'until' field when stopping."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(minutes_from_now=5)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10, pause_after=5)
        result = protection.global_stop(_utcnow())

        assert result.stop is True
        assert result.until is not None
        assert isinstance(result.until, datetime)


# ---------------------------------------------------------------------------
# stop_per_pair tests
# ---------------------------------------------------------------------------

class TestStopPerPair:
    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_stops_eur_usd_on_usd_event(self, MockClient):
        """EUR/USD pair is blocked when a USD event is within the window."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(currency="USD", minutes_from_now=8)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.stop_per_pair("EUR/USD", _utcnow())

        assert result.stop is True

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_stops_eur_usd_on_eur_event(self, MockClient):
        """EUR/USD pair is blocked when a EUR event is within the window."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(currency="EUR", minutes_from_now=8)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.stop_per_pair("EUR/USD", _utcnow())

        assert result.stop is True

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_does_not_stop_eur_usd_on_jpy_event(self, MockClient):
        """EUR/USD pair is NOT blocked by a JPY event."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(currency="JPY", minutes_from_now=5)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.stop_per_pair("EUR/USD", _utcnow())

        assert result.stop is False

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_stops_xau_usd_on_usd_event(self, MockClient):
        """XAU/USD (gold) is blocked by USD macro events."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(title="US CPI", currency="USD", minutes_from_now=9)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.stop_per_pair("XAU/USD", _utcnow())

        assert result.stop is True

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_stops_btc_usdt_on_usd_event(self, MockClient):
        """BTC/USDT is blocked by USD events (USDT treated as USD)."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(title="FOMC Rate Decision", currency="USD", minutes_from_now=4)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.stop_per_pair("BTC/USDT", _utcnow())

        assert result.stop is True

    @patch("qg_freqtrade.protection.QuantGistClient")
    def test_no_stop_outside_window(self, MockClient):
        """pair stop returns False when event is beyond the window."""
        mock_client = MagicMock()
        MockClient.return_value = mock_client
        event = _make_event(currency="USD", minutes_from_now=30)
        mock_client.get_events.return_value = MagicMock(data=[event])

        protection = _make_protection(pause_before=10)
        result = protection.stop_per_pair("EUR/USD", _utcnow())

        assert result.stop is False


# ---------------------------------------------------------------------------
# Utility tests
# ---------------------------------------------------------------------------

class TestEnsureUtc:
    def test_naive_datetime_gets_utc(self):
        naive = datetime(2024, 1, 1, 12, 0, 0)
        aware = _ensure_utc(naive)
        assert aware.tzinfo is not None
        assert aware.tzinfo == timezone.utc

    def test_aware_datetime_converted_to_utc(self):
        from datetime import timedelta

        tz_offset = timezone(timedelta(hours=5))
        aware_5h = datetime(2024, 1, 1, 17, 0, 0, tzinfo=tz_offset)
        utc = _ensure_utc(aware_5h)
        assert utc.hour == 12  # 17:00 UTC+5 == 12:00 UTC
        assert utc.tzinfo == timezone.utc


# ---------------------------------------------------------------------------
# Integration-style: short_desc
# ---------------------------------------------------------------------------

class TestShortDesc:
    def test_returns_string(self):
        protection = _make_protection()
        desc = protection.short_desc()
        assert isinstance(desc, str)
        assert "QuantGistProtection" in desc
        assert "10" in desc  # pause_before
        assert "5" in desc   # pause_after
