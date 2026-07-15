"""计算指数移动平均线（EMA）。

使用 pandas ewm(span=period, adjust=False) 实现标准 EMA，
与常见交易软件（TradingView / 交易所图表）口径一致。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import pandas as pd


def calculate_ema(series: pd.Series, period: int) -> pd.Series:
    """计算指数移动平均线（EMA）。

    Args:
        series: 收盘价序列。
        period: EMA 周期。

    Returns:
        与输入等长的 EMA 序列。

    Raises:
        ValueError: period 非法时抛出。
    """
    if period <= 0:
        raise ValueError("EMA period 必须为正整数")
    return series.astype(float).ewm(span=period, adjust=False).mean()
