"""Gate.io 现货公开 K 线客户端。

文档：GET https://api.gateio.ws/api/v4/spot/candlesticks
无需 API Key。Gate Stock / 代币化股票交易对按官方 currency_pair 格式配置。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from typing import List

from ema_bot.exchanges.base import Candle, ExchangeClient

GATE_INTERVAL_MAP = {
    "1m": "1m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1h",
    "4h": "4h",
    "8h": "8h",
    "1d": "1d",
    "1w": "7d",
}


class GateClient(ExchangeClient):
    """Gate.io 现货 K 线客户端。"""

    name = "gate"
    BASE_URL = "https://api.gateio.ws/api/v4"

    def fetch_klines(self, symbol: str, interval: str, limit: int = 300) -> List[Candle]:
        """从 Gate 拉取 K 线。

        Args:
            symbol: 如 BTC_USDT。
            interval: 统一周期。
            limit: 条数，最大 1000。

        Returns:
            升序 Candle 列表。
        """
        if interval not in GATE_INTERVAL_MAP:
            raise ValueError(
                f"Gate 不支持周期: {interval}，可选: {sorted(GATE_INTERVAL_MAP)}"
            )

        data = self._get_json(
            f"{self.BASE_URL}/spot/candlesticks",
            params={
                "currency_pair": symbol.upper(),
                "interval": GATE_INTERVAL_MAP[interval],
                "limit": min(limit, 1000),
            },
        )
        if not isinstance(data, list):
            raise ValueError(f"Gate 返回异常: {data}")

        candles: List[Candle] = []
        for row in data:
            # [timestamp(s), quote_volume, close, high, low, open, base_volume]
            open_time_ms = int(row[0]) * 1000
            candles.append(
                Candle(
                    open_time=open_time_ms,
                    open=float(row[5]),
                    high=float(row[3]),
                    low=float(row[4]),
                    close=float(row[2]),
                    volume=float(row[6]),
                    close_time=open_time_ms,
                )
            )

        candles.sort(key=lambda c: c.open_time)
        for i in range(len(candles) - 1):
            candles[i].close_time = candles[i + 1].open_time - 1
        return candles
