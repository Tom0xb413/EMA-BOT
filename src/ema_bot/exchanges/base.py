"""交易所行情客户端抽象与公共数据结构。

统一各交易所 K 线返回格式，便于策略层与数据源解耦。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List

import pandas as pd
import requests


@dataclass
class Candle:
    """标准化 K 线。

    Attributes:
        open_time: 开盘时间（毫秒时间戳）。
        open: 开盘价。
        high: 最高价。
        low: 最低价。
        close: 收盘价。
        volume: 成交量。
        close_time: 收盘时间（毫秒时间戳），若交易所未提供则推算。
    """

    open_time: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    close_time: int


class ExchangeClient(ABC):
    """交易所公开行情客户端基类。"""

    name: str = "base"
    timeout: int = 15

    def __init__(self, session: requests.Session | None = None) -> None:
        """初始化 HTTP Session。

        Args:
            session: 可选复用的 requests.Session。
        """
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "ema-crossover-bot/0.1",
                "Accept": "application/json",
            }
        )

    @abstractmethod
    def fetch_klines(self, symbol: str, interval: str, limit: int = 300) -> List[Candle]:
        """拉取指定交易对与周期的 K 线。

        Args:
            symbol: 交易所交易对。
            interval: 统一周期，如 4h / 8h / 1d。
            limit: 返回条数上限。

        Returns:
            按时间升序排列的 Candle 列表。
        """

    def fetch_ohlcv_df(self, symbol: str, interval: str, limit: int = 300) -> pd.DataFrame:
        """拉取 K 线并转为 DataFrame。

        Args:
            symbol: 交易所交易对。
            interval: 统一周期。
            limit: 返回条数上限。

        Returns:
            包含 open_time/open/high/low/close/volume/close_time 的 DataFrame。
        """
        candles = self.fetch_klines(symbol, interval, limit=limit)
        if not candles:
            return pd.DataFrame(
                columns=[
                    "open_time",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    "close_time",
                ]
            )
        return pd.DataFrame([c.__dict__ for c in candles])

    def _get_json(self, url: str, params: dict | None = None) -> object:
        """发送 GET 请求并返回 JSON。

        Args:
            url: 完整 URL。
            params: 查询参数。

        Returns:
            解析后的 JSON 对象。

        Raises:
            requests.HTTPError: HTTP 状态非 2xx。
            ValueError: 响应无法解析为 JSON。
        """
        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        return response.json()
