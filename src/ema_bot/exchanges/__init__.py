"""交易所客户端工厂。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from typing import Dict

from ema_bot.exchanges.base import ExchangeClient
from ema_bot.exchanges.binance import BinanceClient
from ema_bot.exchanges.gate import GateClient
from ema_bot.exchanges.okx import OkxClient


def create_exchange_clients() -> Dict[str, ExchangeClient]:
    """创建默认交易所客户端映射。

    Returns:
        exchange_name -> client 字典。
    """
    return {
        "binance": BinanceClient(),
        "okx": OkxClient(),
        "gate": GateClient(),
    }
