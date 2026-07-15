"""OKX 现货公开 K 线客户端。

文档：GET https://www.okx.com/api/v5/market/candles
无需 API Key。链上/代币化股票若在 OKX 上架，按官方 instId（如 XXX-USDT）配置即可。

说明：OKX 原生不支持 8H，本客户端用 4H K 线聚合合成 8H，以兼容默认策略。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from typing import List

from ema_bot.exchanges.base import Candle, ExchangeClient

# OKX bar 参数大小写敏感；8h 由 4H 聚合生成，不在此映射
OKX_INTERVAL_MAP = {
    "1m": "1m",
    "3m": "3m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1H",
    "2h": "2H",
    "4h": "4H",
    "6h": "6H",
    "12h": "12H",
    "1d": "1D",
    "1w": "1Wutc",
}

EIGHT_HOURS_MS = 8 * 60 * 60 * 1000


class OkxClient(ExchangeClient):
    """OKX 现货 K 线客户端。"""

    name = "okx"
    BASE_URL = "https://www.okx.com"

    def fetch_klines(self, symbol: str, interval: str, limit: int = 300) -> List[Candle]:
        """从 OKX 拉取 K 线。

        Args:
            symbol: 如 BTC-USDT。
            interval: 统一周期。
            limit: 条数，最大 300。

        Returns:
            升序 Candle 列表（OKX 默认倒序，此处反转）。
        """
        if interval == "8h":
            # OKX 无原生 8H，拉取足够多的 4H 后聚合
            raw = self._fetch_raw(symbol, "4h", limit=min(limit * 2, 300))
            return self._aggregate_to_8h(raw, limit=limit)

        if interval not in OKX_INTERVAL_MAP:
            raise ValueError(f"OKX 不支持周期: {interval}")

        return self._fetch_raw(symbol, interval, limit=limit)

    def _fetch_raw(self, symbol: str, interval: str, limit: int) -> List[Candle]:
        """按 OKX 原生周期拉取并标准化。

        Args:
            symbol: 交易对。
            interval: 已在 OKX_INTERVAL_MAP 中的统一周期。
            limit: 条数。

        Returns:
            升序 Candle 列表。
        """
        payload = self._get_json(
            f"{self.BASE_URL}/api/v5/market/candles",
            params={
                "instId": symbol.upper(),
                "bar": OKX_INTERVAL_MAP[interval],
                "limit": str(min(limit, 300)),
            },
        )
        if not isinstance(payload, dict) or payload.get("code") != "0":
            raise ValueError(f"OKX 返回异常: {payload}")

        rows = payload.get("data") or []
        candles: List[Candle] = []
        for row in reversed(rows):
            open_time = int(row[0])
            candles.append(
                Candle(
                    open_time=open_time,
                    open=float(row[1]),
                    high=float(row[2]),
                    low=float(row[3]),
                    close=float(row[4]),
                    volume=float(row[5]),
                    close_time=open_time,
                )
            )

        for i in range(len(candles) - 1):
            candles[i].close_time = candles[i + 1].open_time - 1
        if candles:
            candles[-1].close_time = candles[-1].open_time
        return candles

    @staticmethod
    def _aggregate_to_8h(candles_4h: List[Candle], limit: int) -> List[Candle]:
        """将 4H K 线按 UTC 8 小时边界聚合成 8H。

        Args:
            candles_4h: 升序 4H K 线。
            limit: 返回的 8H 条数上限。

        Returns:
            升序 8H Candle 列表。
        """
        buckets: dict[int, List[Candle]] = {}
        for candle in candles_4h:
            bucket_start = candle.open_time - (candle.open_time % EIGHT_HOURS_MS)
            buckets.setdefault(bucket_start, []).append(candle)

        aggregated: List[Candle] = []
        for start in sorted(buckets):
            group = sorted(buckets[start], key=lambda c: c.open_time)
            aggregated.append(
                Candle(
                    open_time=start,
                    open=group[0].open,
                    high=max(c.high for c in group),
                    low=min(c.low for c in group),
                    close=group[-1].close,
                    volume=sum(c.volume for c in group),
                    close_time=start + EIGHT_HOURS_MS - 1,
                )
            )
        return aggregated[-limit:]
