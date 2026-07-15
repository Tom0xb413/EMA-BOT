"""EMA 均线交叉策略检测。

通过比较相邻两根 K 线上快慢 EMA 的相对位置，识别金叉 / 死叉。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

import pandas as pd

from ema_bot.indicators.ema import calculate_ema


class CrossType(str, Enum):
    """交叉类型枚举。"""

    GOLDEN = "golden"
    DEATH = "death"


@dataclass
class CrossSignal:
    """一次交叉信号。

    Attributes:
        cross_type: 金叉或死叉。
        candle_open_time: 触发判定的那根 K 线开盘时间（毫秒）。
        candle_close_time: 该 K 线收盘时间（毫秒）。
        fast_ema: 快线数值。
        slow_ema: 慢线数值。
        close_price: 收盘价。
        fast_period: 快线周期。
        slow_period: 慢线周期。
    """

    cross_type: CrossType
    candle_open_time: int
    candle_close_time: int
    fast_ema: float
    slow_ema: float
    close_price: float
    fast_period: int
    slow_period: int


def detect_ema_crossover(
    df: pd.DataFrame,
    fast_period: int,
    slow_period: int,
    closed_candle_only: bool = True,
) -> Optional[CrossSignal]:
    """检测最新可用 K 线上是否发生 EMA 交叉。

    判定逻辑：
    - 取用于判定的两根相邻 K 线（前一根 vs 当前根）
    - 金叉：前一根 fast <= slow，当前根 fast > slow
    - 死叉：前一根 fast >= slow，当前根 fast < slow

    Args:
        df: 含 close / open_time / close_time 的 OHLCV DataFrame，按时间升序。
        fast_period: 快线周期。
        slow_period: 慢线周期。
        closed_candle_only: True 时丢弃最后一根未收盘 K 线。

    Returns:
        若最新判定点发生交叉则返回 CrossSignal，否则 None。
    """
    if df is None or df.empty:
        return None

    work = df.copy()
    if closed_candle_only and len(work) >= 2:
        # 多数交易所最后一根为“进行中”K 线，默认剔除以减少假信号
        now_ms = int(pd.Timestamp.utcnow().timestamp() * 1000)
        last_close = int(work.iloc[-1]["close_time"])
        # close_time == open_time 表示上游未提供真实收盘时间，保守剔除最后一根
        if last_close <= work.iloc[-1]["open_time"] or last_close > now_ms:
            work = work.iloc[:-1]

    min_bars = slow_period + 2
    if len(work) < min_bars:
        return None

    work["ema_fast"] = calculate_ema(work["close"], fast_period)
    work["ema_slow"] = calculate_ema(work["close"], slow_period)

    prev = work.iloc[-2]
    curr = work.iloc[-1]

    prev_fast = float(prev["ema_fast"])
    prev_slow = float(prev["ema_slow"])
    curr_fast = float(curr["ema_fast"])
    curr_slow = float(curr["ema_slow"])

    cross_type: Optional[CrossType] = None
    if prev_fast <= prev_slow and curr_fast > curr_slow:
        cross_type = CrossType.GOLDEN
    elif prev_fast >= prev_slow and curr_fast < curr_slow:
        cross_type = CrossType.DEATH

    if cross_type is None:
        return None

    return CrossSignal(
        cross_type=cross_type,
        candle_open_time=int(curr["open_time"]),
        candle_close_time=int(curr["close_time"]),
        fast_ema=curr_fast,
        slow_ema=curr_slow,
        close_price=float(curr["close"]),
        fast_period=fast_period,
        slow_period=slow_period,
    )


def should_alert(cross_type: CrossType, alert_on: str) -> bool:
    """根据用户配置的 alert_on 判断是否需要推送。

    Args:
        cross_type: 检测到的交叉类型。
        alert_on: golden / death / both。

    Returns:
        是否应推送。
    """
    if alert_on == "both":
        return True
    return alert_on == cross_type.value
