"""状态去重与企业微信推送单元测试。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from ema_bot.notifiers.base import AlertMessage
from ema_bot.notifiers.wecom import WeComNotifier
from ema_bot.state.store import StateStore
from ema_bot.strategy.crossover import CrossSignal, CrossType


def test_state_dedup(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    key = StateStore.make_key("binance", "BTCUSDT", "4h", "golden", 123)
    assert not store.already_sent(key)
    store.mark_sent(key)
    assert store.already_sent(key)

    store2 = StateStore(tmp_path / "state.json")
    assert store2.already_sent(key)


def test_wecom_send_markdown() -> None:
    session = MagicMock()
    response = MagicMock()
    response.json.return_value = {"errcode": 0, "errmsg": "ok"}
    response.raise_for_status.return_value = None
    session.post.return_value = response

    notifier = WeComNotifier(
        webhook_url="https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=test",
        session=session,
    )
    message = AlertMessage(
        symbol_name="BTC",
        exchange="binance",
        market_symbol="BTCUSDT",
        interval="4h",
        signal=CrossSignal(
            cross_type=CrossType.GOLDEN,
            candle_open_time=1_700_000_000_000,
            candle_close_time=1_700_014_400_000,
            fast_ema=100.1,
            slow_ema=99.9,
            close_price=101.0,
            fast_period=50,
            slow_period=100,
        ),
    )
    notifier.send(message)
    assert session.post.called
    payload = session.post.call_args.kwargs["json"]
    assert payload["msgtype"] == "markdown"
    assert "EMA" in payload["markdown"]["content"]
