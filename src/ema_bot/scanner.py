"""扫描调度：拉取行情、检测交叉、推送提醒。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import logging
from typing import Dict, List

from ema_bot.config import AppConfig, resolve_strategy
from ema_bot.exchanges.base import ExchangeClient
from ema_bot.notifiers.base import AlertMessage, Notifier
from ema_bot.state.store import StateStore
from ema_bot.strategy.crossover import detect_ema_crossover, should_alert

logger = logging.getLogger(__name__)


class AlertScanner:
    """EMA 交叉扫描器。"""

    def __init__(
        self,
        config: AppConfig,
        clients: Dict[str, ExchangeClient],
        notifiers: List[Notifier],
        state: StateStore,
    ) -> None:
        """初始化扫描器。

        Args:
            config: 应用配置。
            clients: 交易所客户端映射。
            notifiers: 推送器列表。
            state: 去重状态存储。
        """
        self.config = config
        self.clients = clients
        self.notifiers = notifiers
        self.state = state

    def run_once(self) -> int:
        """执行一轮全量扫描。

        Returns:
            本轮成功推送的提醒条数。
        """
        sent_count = 0
        for symbol_cfg in self.config.symbols:
            strategy = resolve_strategy(symbol_cfg, self.config.strategy)
            client = self.clients.get(symbol_cfg.exchange)
            if client is None:
                logger.error("未找到交易所客户端: %s", symbol_cfg.exchange)
                continue

            for interval in strategy.intervals:
                try:
                    sent_count += self._scan_one(
                        symbol_cfg.name,
                        symbol_cfg.exchange,
                        symbol_cfg.symbol,
                        interval,
                        strategy.fast_period,
                        strategy.slow_period,
                        strategy.alert_on,
                        strategy.closed_candle_only,
                        client,
                    )
                except Exception as exc:  # noqa: BLE001
                    logger.exception(
                        "扫描失败 %s %s %s: %s",
                        symbol_cfg.exchange,
                        symbol_cfg.symbol,
                        interval,
                        exc,
                    )
        return sent_count

    def _scan_one(
        self,
        name: str,
        exchange: str,
        market_symbol: str,
        interval: str,
        fast_period: int,
        slow_period: int,
        alert_on: str,
        closed_candle_only: bool,
        client: ExchangeClient,
    ) -> int:
        """扫描单个标的的单个周期。

        Args:
            name: 展示名。
            exchange: 交易所。
            market_symbol: 交易对。
            interval: 周期。
            fast_period: 快线。
            slow_period: 慢线。
            alert_on: 提醒过滤。
            closed_candle_only: 是否仅收盘 K 线。
            client: 行情客户端。

        Returns:
            推送条数（0 或 1）。
        """
        # 多取一些 K 线，确保慢线 EMA 收敛足够
        limit = max(slow_period * 3, 150)
        df = client.fetch_ohlcv_df(market_symbol, interval, limit=limit)
        signal = detect_ema_crossover(
            df,
            fast_period=fast_period,
            slow_period=slow_period,
            closed_candle_only=closed_candle_only,
        )
        if signal is None:
            logger.debug(
                "无交叉: %s %s %s EMA%s/%s",
                exchange,
                market_symbol,
                interval,
                fast_period,
                slow_period,
            )
            return 0

        if not should_alert(signal.cross_type, alert_on):
            logger.info(
                "交叉被策略过滤: %s %s %s %s",
                exchange,
                market_symbol,
                interval,
                signal.cross_type.value,
            )
            return 0

        key = StateStore.make_key(
            exchange,
            market_symbol,
            interval,
            signal.cross_type.value,
            signal.candle_open_time,
        )
        if self.state.already_sent(key):
            logger.debug("已推送过，跳过: %s", key)
            return 0

        message = AlertMessage(
            symbol_name=name,
            exchange=exchange,
            market_symbol=market_symbol,
            interval=interval,
            signal=signal,
        )
        for notifier in self.notifiers:
            notifier.send(message)

        self.state.mark_sent(key)
        logger.info(
            "已推送 %s 交叉: %s %s %s",
            signal.cross_type.value,
            exchange,
            market_symbol,
            interval,
        )
        return 1
