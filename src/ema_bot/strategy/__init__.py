"""策略包。

@author Tom
@since 2026-07-15
"""

from ema_bot.strategy.crossover import CrossSignal, CrossType, detect_ema_crossover, should_alert

__all__ = ["CrossSignal", "CrossType", "detect_ema_crossover", "should_alert"]
