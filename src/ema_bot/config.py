"""配置加载与校验模块。

负责从 YAML 读取用户配置，合并默认策略，并校验交易所、周期、推送参数的合法性，
避免运行期因配置错误导致静默失败。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

SUPPORTED_EXCHANGES = {"binance", "okx", "gate"}
SUPPORTED_INTERVALS = {
    "1m",
    "3m",
    "5m",
    "15m",
    "30m",
    "1h",
    "2h",
    "4h",
    "6h",
    "8h",
    "12h",
    "1d",
    "1w",
}
SUPPORTED_ALERT_ON = {"golden", "death", "both"}


@dataclass
class StrategyConfig:
    """EMA 交叉策略配置。

    Attributes:
        fast_period: 快线 EMA 周期。
        slow_period: 慢线 EMA 周期。
        intervals: 需要扫描的 K 线周期列表。
        alert_on: 提醒类型：golden / death / both。
        closed_candle_only: 是否仅使用已收盘 K 线判定交叉。
    """

    fast_period: int = 50
    slow_period: int = 100
    intervals: List[str] = field(default_factory=lambda: ["4h", "8h", "1d"])
    alert_on: str = "both"
    closed_candle_only: bool = True

    def validate(self) -> None:
        """校验策略字段合法性。

        Raises:
            ValueError: 当周期、交叉类型或 interval 非法时抛出。
        """
        if self.fast_period <= 0 or self.slow_period <= 0:
            raise ValueError("EMA 周期必须为正整数")
        if self.fast_period >= self.slow_period:
            raise ValueError(
                f"快线周期({self.fast_period})必须小于慢线周期({self.slow_period})"
            )
        if self.alert_on not in SUPPORTED_ALERT_ON:
            raise ValueError(f"alert_on 仅支持: {sorted(SUPPORTED_ALERT_ON)}")
        for interval in self.intervals:
            if interval not in SUPPORTED_INTERVALS:
                raise ValueError(
                    f"不支持的周期 {interval}，可选: {sorted(SUPPORTED_INTERVALS)}"
                )


@dataclass
class SymbolConfig:
    """关注标的配置。

    Attributes:
        name: 展示用名称。
        exchange: 数据源交易所。
        symbol: 交易所交易对代码。
        strategy: 可选，覆盖全局默认策略。
    """

    name: str
    exchange: str
    symbol: str
    strategy: Optional[StrategyConfig] = None

    def validate(self) -> None:
        """校验标的字段合法性。"""
        if self.exchange not in SUPPORTED_EXCHANGES:
            raise ValueError(
                f"标的 {self.name} 的 exchange 仅支持: {sorted(SUPPORTED_EXCHANGES)}"
            )
        if not self.symbol:
            raise ValueError(f"标的 {self.name} 缺少 symbol")
        if self.strategy is not None:
            self.strategy.validate()


@dataclass
class WeComNotifierConfig:
    """企业微信机器人推送配置。

    Attributes:
        enabled: 是否启用。
        webhook_url: 群机器人 Webhook URL。
        mention_all: 是否 @所有人。
    """

    enabled: bool = True
    webhook_url: str = ""
    mention_all: bool = False

    def validate(self) -> None:
        """校验企业微信配置。"""
        if self.enabled and not self.webhook_url:
            raise ValueError("企业微信 webhook_url 不能为空")
        if self.enabled and "qyapi.weixin.qq.com" not in self.webhook_url:
            raise ValueError("企业微信 webhook_url 格式不正确")


@dataclass
class AppConfig:
    """应用总配置。

    Attributes:
        scan_interval_seconds: 扫描间隔秒数。
        log_level: 日志级别。
        state_file: 状态持久化路径。
        strategy: 默认策略。
        symbols: 关注标的列表。
        notifiers: 已启用的推送器配置列表。
    """

    scan_interval_seconds: int = 60
    log_level: str = "INFO"
    state_file: str = "data/state.json"
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    symbols: List[SymbolConfig] = field(default_factory=list)
    notifiers: List[WeComNotifierConfig] = field(default_factory=list)

    def validate(self) -> None:
        """校验整份配置。"""
        if self.scan_interval_seconds < 10:
            raise ValueError("scan_interval_seconds 建议至少 10 秒")
        self.strategy.validate()
        if not self.symbols:
            raise ValueError("至少配置一个标的 symbols")
        for symbol in self.symbols:
            symbol.validate()
        enabled = [n for n in self.notifiers if n.enabled]
        if not enabled:
            raise ValueError("至少启用一个推送平台 notifiers")
        for notifier in enabled:
            notifier.validate()


def _merge_strategy(default: StrategyConfig, override: Optional[Dict[str, Any]]) -> StrategyConfig:
    """将局部策略覆盖合并到默认策略。

    Args:
        default: 全局默认策略。
        override: 标的级覆盖字典，可为 None。

    Returns:
        合并后的 StrategyConfig。
    """
    if not override:
        return StrategyConfig(
            fast_period=default.fast_period,
            slow_period=default.slow_period,
            intervals=list(default.intervals),
            alert_on=default.alert_on,
            closed_candle_only=default.closed_candle_only,
        )
    return StrategyConfig(
        fast_period=int(override.get("fast_period", default.fast_period)),
        slow_period=int(override.get("slow_period", default.slow_period)),
        intervals=list(override.get("intervals", default.intervals)),
        alert_on=str(override.get("alert_on", default.alert_on)),
        closed_candle_only=bool(
            override.get("closed_candle_only", default.closed_candle_only)
        ),
    )


def load_config(path: str | Path) -> AppConfig:
    """从 YAML 文件加载并校验配置。

    Args:
        path: 配置文件路径。

    Returns:
        校验通过的 AppConfig。

    Raises:
        FileNotFoundError: 配置文件不存在。
        ValueError: 配置内容非法。
    """
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    with config_path.open("r", encoding="utf-8") as fp:
        raw: Dict[str, Any] = yaml.safe_load(fp) or {}

    default_strategy = _merge_strategy(
        StrategyConfig(),
        raw.get("strategy"),
    )

    symbols: List[SymbolConfig] = []
    for item in raw.get("symbols", []):
        local_strategy = None
        if "strategy" in item and item["strategy"] is not None:
            local_strategy = _merge_strategy(default_strategy, item["strategy"])
        symbols.append(
            SymbolConfig(
                name=str(item["name"]),
                exchange=str(item["exchange"]).lower(),
                symbol=str(item["symbol"]),
                strategy=local_strategy,
            )
        )

    notifiers: List[WeComNotifierConfig] = []
    for item in raw.get("notifiers", []):
        ntype = str(item.get("type", "")).lower()
        if ntype != "wecom":
            raise ValueError(f"暂不支持的推送平台: {ntype}（当前仅支持 wecom）")
        notifiers.append(
            WeComNotifierConfig(
                enabled=bool(item.get("enabled", True)),
                webhook_url=str(item.get("webhook_url", "")),
                mention_all=bool(item.get("mention_all", False)),
            )
        )

    app = AppConfig(
        scan_interval_seconds=int(raw.get("scan_interval_seconds", 60)),
        log_level=str(raw.get("log_level", "INFO")).upper(),
        state_file=str(raw.get("state_file", "data/state.json")),
        strategy=default_strategy,
        symbols=symbols,
        notifiers=notifiers,
    )
    app.validate()
    return app


def resolve_strategy(symbol: SymbolConfig, default: StrategyConfig) -> StrategyConfig:
    """获取标的最终生效策略。

    Args:
        symbol: 标的配置。
        default: 全局默认策略。

    Returns:
        标的级策略（若有）或默认策略。
    """
    return symbol.strategy or default
