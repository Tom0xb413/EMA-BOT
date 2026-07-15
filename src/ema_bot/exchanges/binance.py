"""币安现货公开 K 线客户端。

文档：GET https://api.binance.com/api/v3/klines
无需 API Key，适用于加密货币现货及已在币安上线的代币化资产交易对。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from typing import List

from ema_bot.exchanges.base import Candle, ExchangeClient

BINANCE_INTERVAL_MAP = {
    "1m": "1m",
    "3m": "3m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1h",
    "2h": "2h",
    "4h": "4h",
    "6h": "6h",
    "8h": "8h",
    "12h": "12h",
    "1d": "1d",
    "1w": "1w",
}


class BinanceClient(ExchangeClient):
    """币安现货 K 线客户端。"""

    name = "binance"
    # 主站在部分地区会返回 451，依次回退到官方行情镜像
    BASE_URLS = (
        "https://api.binance.com",
        "https://data-api.binance.vision",
        "https://api.binance.us",
    )

    def fetch_klines(self, symbol: str, interval: str, limit: int = 300) -> List[Candle]:
        """从币安拉取 K 线。

        Args:
            symbol: 如 BTCUSDT。
            interval: 统一周期。
            limit: 条数，最大 1000。

        Returns:
            升序 Candle 列表。
        """
        if interval not in BINANCE_INTERVAL_MAP:
            raise ValueError(f"币安不支持周期: {interval}")

        params = {
            "symbol": symbol.upper(),
            "interval": BINANCE_INTERVAL_MAP[interval],
            "limit": min(limit, 1000),
        }
        data = self._get_json_with_fallback("/api/v3/klines", params)
        candles: List[Candle] = []
        for row in data:
            candles.append(
                Candle(
                    open_time=int(row[0]),
                    open=float(row[1]),
                    high=float(row[2]),
                    low=float(row[3]),
                    close=float(row[4]),
                    volume=float(row[5]),
                    close_time=int(row[6]),
                )
            )
        return candles

    def _get_json_with_fallback(self, path: str, params: dict) -> object:
        """按 BASE_URLS 顺序尝试请求，直到成功。

        Args:
            path: API 路径，如 /api/v3/klines。
            params: 查询参数。

        Returns:
            JSON 响应对象。

        Raises:
            最后一个失败请求对应的异常。
        """
        last_error: Exception | None = None
        for base in self.BASE_URLS:
            try:
                return self._get_json(f"{base}{path}", params=params)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue
        assert last_error is not None
        raise last_error
