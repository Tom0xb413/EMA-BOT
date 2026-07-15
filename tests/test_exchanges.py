"""交易所周期映射冒烟测试（不依赖外网也可跑通部分逻辑）。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from unittest.mock import MagicMock

from ema_bot.exchanges.binance import BinanceClient
from ema_bot.exchanges.gate import GateClient
from ema_bot.exchanges.okx import OkxClient


def test_binance_parse() -> None:
    client = BinanceClient(session=MagicMock())
    client._get_json = MagicMock(  # type: ignore[method-assign]
        return_value=[
            [
                1500000000000,
                "1",
                "2",
                "0.5",
                "1.5",
                "100",
                1500003599999,
                "0",
                0,
                "0",
                "0",
                "0",
            ]
        ]
    )
    candles = client.fetch_klines("BTCUSDT", "4h", limit=1)
    assert len(candles) == 1
    assert candles[0].close == 1.5


def test_okx_parse() -> None:
    client = OkxClient(session=MagicMock())
    client._get_json = MagicMock(  # type: ignore[method-assign]
        return_value={
            "code": "0",
            "data": [
                ["1500003600000", "2", "3", "1", "2.5", "10", "10", "10", "1"],
                ["1500000000000", "1", "2", "0.5", "1.5", "10", "10", "10", "1"],
            ],
        }
    )
    candles = client.fetch_klines("BTC-USDT", "4h", limit=2)
    assert len(candles) == 2
    assert candles[0].open_time < candles[1].open_time


def test_okx_aggregate_8h() -> None:
    client = OkxClient(session=MagicMock())
    # 两根同属一个 8H 桶的 4H（bucket = floor(ts/8h)*8h）
    t0 = 1_704_067_200_000  # 对齐到 8h 边界的示例时间
    t1 = t0 + 4 * 60 * 60 * 1000
    client._get_json = MagicMock(  # type: ignore[method-assign]
        return_value={
            "code": "0",
            "data": [
                [str(t1), "2", "3", "1.5", "2.5", "20", "20", "20", "1"],
                [str(t0), "1", "2", "0.5", "1.8", "10", "10", "10", "1"],
            ],
        }
    )
    candles = client.fetch_klines("BTC-USDT", "8h", limit=10)
    assert len(candles) == 1
    assert candles[0].open == 1.0
    assert candles[0].close == 2.5
    assert candles[0].high == 3.0
    assert candles[0].low == 0.5
    assert candles[0].volume == 30.0


def test_gate_parse() -> None:
    client = GateClient(session=MagicMock())
    client._get_json = MagicMock(  # type: ignore[method-assign]
        return_value=[
            ["1500000000", "100", "1.5", "2", "0.5", "1", "50"],
            ["1500003600", "120", "2.5", "3", "1", "2", "60"],
        ]
    )
    candles = client.fetch_klines("BTC_USDT", "4h", limit=2)
    assert len(candles) == 2
    assert candles[0].close == 1.5
    assert candles[1].open == 2.0
