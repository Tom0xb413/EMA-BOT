"""EMA 交叉策略单元测试。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import pandas as pd

from ema_bot.indicators.ema import calculate_ema
from ema_bot.strategy.crossover import CrossType, detect_ema_crossover, should_alert


def _make_df(closes: list[float]) -> pd.DataFrame:
    rows = []
    for i, close in enumerate(closes):
        open_time = 1_700_000_000_000 + i * 3_600_000
        rows.append(
            {
                "open_time": open_time,
                "open": close,
                "high": close,
                "low": close,
                "close": close,
                "volume": 1.0,
                "close_time": open_time + 3_599_999,
            }
        )
    return pd.DataFrame(rows)


def _build_series_ending_with_cross(cross: CrossType) -> pd.DataFrame:
    """构造使交叉恰好发生在最后一根 K 线的价格序列。

    先用一段趋势让快慢线分离，再反向强拉，直到最新一根出现目标交叉。
    """
    fast_period, slow_period = 5, 20
    if cross == CrossType.GOLDEN:
        base = [120 - i * 0.8 for i in range(60)]
        impulse_start = base[-1]
        step = 3.0
    else:
        base = [80 + i * 0.8 for i in range(60)]
        impulse_start = base[-1]
        step = -3.0

    closes = list(base)
    for i in range(1, 80):
        closes.append(impulse_start + i * step)
        df = _make_df(closes)
        ema_fast = calculate_ema(df["close"], fast_period)
        ema_slow = calculate_ema(df["close"], slow_period)
        prev_fast, prev_slow = float(ema_fast.iloc[-2]), float(ema_slow.iloc[-2])
        curr_fast, curr_slow = float(ema_fast.iloc[-1]), float(ema_slow.iloc[-1])
        if cross == CrossType.GOLDEN and prev_fast <= prev_slow and curr_fast > curr_slow:
            return df
        if cross == CrossType.DEATH and prev_fast >= prev_slow and curr_fast < curr_slow:
            return df
    raise AssertionError(f"未能构造 {cross.value} 交叉样本")


def test_detect_golden_cross() -> None:
    df = _build_series_ending_with_cross(CrossType.GOLDEN)
    signal = detect_ema_crossover(
        df, fast_period=5, slow_period=20, closed_candle_only=False
    )
    assert signal is not None
    assert signal.cross_type == CrossType.GOLDEN


def test_detect_death_cross() -> None:
    df = _build_series_ending_with_cross(CrossType.DEATH)
    signal = detect_ema_crossover(
        df, fast_period=5, slow_period=20, closed_candle_only=False
    )
    assert signal is not None
    assert signal.cross_type == CrossType.DEATH


def test_no_cross_on_flat() -> None:
    df = _make_df([100.0] * 80)
    signal = detect_ema_crossover(
        df, fast_period=5, slow_period=20, closed_candle_only=False
    )
    assert signal is None


def test_should_alert_filter() -> None:
    assert should_alert(CrossType.GOLDEN, "both")
    assert should_alert(CrossType.GOLDEN, "golden")
    assert not should_alert(CrossType.GOLDEN, "death")
    assert should_alert(CrossType.DEATH, "death")
