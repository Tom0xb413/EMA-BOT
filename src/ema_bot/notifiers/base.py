"""推送器抽象基类。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from ema_bot.strategy.crossover import CrossSignal, CrossType


@dataclass
class AlertMessage:
    """待推送的提醒内容。

    Attributes:
        symbol_name: 展示名称。
        exchange: 交易所。
        market_symbol: 交易对。
        interval: K 线周期。
        signal: 交叉信号。
    """

    symbol_name: str
    exchange: str
    market_symbol: str
    interval: str
    signal: CrossSignal

    def to_text(self) -> str:
        """渲染为纯文本消息。

        Returns:
            适合企业微信 text 类型的消息正文。
        """
        title = "金叉（看多）" if self.signal.cross_type == CrossType.GOLDEN else "死叉（看空）"
        emoji = "🟢" if self.signal.cross_type == CrossType.GOLDEN else "🔴"
        ts = datetime.fromtimestamp(
            self.signal.candle_open_time / 1000, tz=timezone.utc
        ).strftime("%Y-%m-%d %H:%M UTC")
        return (
            f"{emoji} EMA 交叉提醒\n"
            f"标的: {self.symbol_name} ({self.market_symbol})\n"
            f"交易所: {self.exchange.upper()}\n"
            f"周期: {self.interval}\n"
            f"信号: {title}\n"
            f"策略: EMA{self.signal.fast_period} / EMA{self.signal.slow_period}\n"
            f"快线: {self.signal.fast_ema:.6f}\n"
            f"慢线: {self.signal.slow_ema:.6f}\n"
            f"收盘价: {self.signal.close_price:.6f}\n"
            f"K线时间: {ts}"
        )


class Notifier(ABC):
    """推送平台抽象。"""

    name: str = "base"

    @abstractmethod
    def send(self, message: AlertMessage) -> None:
        """发送一条提醒。

        Args:
            message: 提醒内容。
        """


def format_markdown(message: AlertMessage) -> str:
    """渲染 Markdown 消息（企业微信 markdown 类型）。

    Args:
        message: 提醒内容。

    Returns:
        Markdown 字符串。
    """
    title = "金叉" if message.signal.cross_type == CrossType.GOLDEN else "死叉"
    color = "info" if message.signal.cross_type == CrossType.GOLDEN else "warning"
    ts = datetime.fromtimestamp(
        message.signal.candle_open_time / 1000, tz=timezone.utc
    ).strftime("%Y-%m-%d %H:%M UTC")
    return (
        f"## <font color=\"{color}\">EMA {title}提醒</font>\n"
        f"> 标的: <font color=\"comment\">{message.symbol_name}</font> "
        f"({message.market_symbol})\n"
        f"> 交易所: {message.exchange.upper()} | 周期: **{message.interval}**\n"
        f"> 策略: EMA{message.signal.fast_period} / EMA{message.signal.slow_period}\n"
        f"> 快线: {message.signal.fast_ema:.6f} | 慢线: {message.signal.slow_ema:.6f}\n"
        f"> 收盘价: {message.signal.close_price:.6f}\n"
        f"> K线时间: {ts}"
    )
