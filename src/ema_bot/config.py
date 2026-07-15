"""配置加载、校验与持久化模块。

负责从 YAML 读取用户配置，合并默认策略，并校验交易所、周期、推送参数的合法性，
避免运行期因配置错误导致静默失败。Web 配置界面也通过本模块读写配置。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import copy
import hashlib
import hmac
import os
import secrets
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
PASSWORD_HASH_PREFIX = "pbkdf2_sha256"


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
class WebConfig:
    """Web 配置界面设置。

    Attributes:
        enabled: 是否启用 Web 服务。
        host: 监听地址。
        port: 监听端口。
        secret_key: Session 签名密钥。
        password: 明文密码（仅兼容旧配置；优先使用 password_hash）。
        password_hash: PBKDF2 密码哈希。
    """

    enabled: bool = True
    host: str = "127.0.0.1"
    port: int = 8080
    secret_key: str = ""
    password: str = ""
    password_hash: str = ""

    def validate(self) -> None:
        """校验 Web 配置。"""
        if self.port <= 0 or self.port > 65535:
            raise ValueError("web.port 必须在 1-65535 之间")
        if not self.secret_key:
            raise ValueError("web.secret_key 不能为空")
        if not self.password and not self.password_hash:
            raise ValueError("请设置 web.password 或 web.password_hash")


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
        web: Web 配置界面设置。
    """

    scan_interval_seconds: int = 60
    log_level: str = "INFO"
    state_file: str = "data/state.json"
    strategy: StrategyConfig = field(default_factory=StrategyConfig)
    symbols: List[SymbolConfig] = field(default_factory=list)
    notifiers: List[WeComNotifierConfig] = field(default_factory=list)
    web: WebConfig = field(default_factory=WebConfig)

    def validate(self, *, require_web_auth: bool = False) -> None:
        """校验整份配置。

        Args:
            require_web_auth: True 时强制校验 Web 登录相关字段。
        """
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
        if require_web_auth:
            self.web.validate()


def hash_password(password: str, *, salt: str | None = None, iterations: int = 120_000) -> str:
    """生成 PBKDF2-SHA256 密码哈希。

    Args:
        password: 明文密码。
        salt: 可选盐；为空时随机生成。
        iterations: PBKDF2 迭代次数。

    Returns:
        形如 pbkdf2_sha256$iterations$salt$digest 的字符串。
    """
    if not password:
        raise ValueError("密码不能为空")
    salt_value = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_value.encode("utf-8"),
        iterations,
    ).hex()
    return f"{PASSWORD_HASH_PREFIX}${iterations}${salt_value}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    """校验明文密码是否匹配哈希。

    Args:
        password: 用户输入的明文密码。
        password_hash: 存储的哈希。

    Returns:
        匹配返回 True。
    """
    try:
        algo, iterations_s, salt, expected = password_hash.split("$", 3)
        if algo != PASSWORD_HASH_PREFIX:
            return False
        iterations = int(iterations_s)
    except ValueError:
        return False
    actual = hash_password(password, salt=salt, iterations=iterations)
    return hmac.compare_digest(actual, password_hash)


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


def _parse_web_config(raw_web: Optional[Dict[str, Any]]) -> WebConfig:
    """解析 web 配置段。

    Args:
        raw_web: YAML 中的 web 字典。

    Returns:
        WebConfig 实例。
    """
    raw_web = raw_web or {}
    secret_key = str(raw_web.get("secret_key") or "")
    if not secret_key:
        secret_key = os.environ.get("EMA_WEB_SECRET", "") or secrets.token_hex(24)
    password = str(raw_web.get("password") or os.environ.get("EMA_WEB_PASSWORD", "") or "")
    password_hash = str(raw_web.get("password_hash") or "")
    return WebConfig(
        enabled=bool(raw_web.get("enabled", True)),
        host=str(raw_web.get("host", "127.0.0.1")),
        port=int(raw_web.get("port", 8080)),
        secret_key=secret_key,
        password=password,
        password_hash=password_hash,
    )


def load_raw_config(path: str | Path) -> Dict[str, Any]:
    """读取原始 YAML 字典（不做完整业务校验）。

    Args:
        path: 配置文件路径。

    Returns:
        配置字典；文件不存在时返回带默认值的空骨架。
    """
    config_path = Path(path)
    if not config_path.exists():
        return {
            "scan_interval_seconds": 60,
            "log_level": "INFO",
            "state_file": "data/state.json",
            "strategy": {
                "fast_period": 50,
                "slow_period": 100,
                "intervals": ["4h", "8h", "1d"],
                "alert_on": "both",
                "closed_candle_only": True,
            },
            "symbols": [],
            "notifiers": [
                {
                    "type": "wecom",
                    "enabled": True,
                    "webhook_url": "",
                    "mention_all": False,
                }
            ],
            "web": {
                "enabled": True,
                "host": "127.0.0.1",
                "port": 8080,
                "secret_key": secrets.token_hex(24),
                "password": "admin123",
            },
        }
    with config_path.open("r", encoding="utf-8") as fp:
        raw: Dict[str, Any] = yaml.safe_load(fp) or {}
    return raw


def parse_config_dict(raw: Dict[str, Any], *, require_web_auth: bool = False) -> AppConfig:
    """将字典解析为 AppConfig 并校验。

    Args:
        raw: 配置字典。
        require_web_auth: 是否强制校验 Web 登录配置。

    Returns:
        AppConfig。
    """
    default_strategy = _merge_strategy(StrategyConfig(), raw.get("strategy"))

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
        web=_parse_web_config(raw.get("web")),
    )
    app.validate(require_web_auth=require_web_auth)
    return app


def load_config(path: str | Path, *, require_web_auth: bool = False) -> AppConfig:
    """从 YAML 文件加载并校验配置。

    Args:
        path: 配置文件路径。
        require_web_auth: 是否强制校验 Web 登录配置。

    Returns:
        校验通过的 AppConfig。

    Raises:
        FileNotFoundError: 配置文件不存在。
        ValueError: 配置内容非法。
    """
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    return parse_config_dict(load_raw_config(config_path), require_web_auth=require_web_auth)


def save_config(path: str | Path, raw: Dict[str, Any]) -> None:
    """校验并写入配置文件。

    若 web.new_password 存在，会生成 password_hash 并移除明文密码字段。

    Args:
        path: 配置文件路径。
        raw: 待保存的配置字典。

    Raises:
        ValueError: 配置校验失败。
    """
    payload = copy.deepcopy(raw)
    web = dict(payload.get("web") or {})
    new_password = str(web.pop("new_password", "") or "")
    if new_password:
        web["password_hash"] = hash_password(new_password)
        web.pop("password", None)
    elif web.get("password") and not web.get("password_hash"):
        web["password_hash"] = hash_password(str(web["password"]))
        web.pop("password", None)
    payload["web"] = web

    parse_config_dict(payload, require_web_auth=False)

    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    with config_path.open("w", encoding="utf-8") as fp:
        yaml.safe_dump(
            payload,
            fp,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
        )


def check_web_password(web: WebConfig, password: str) -> bool:
    """校验 Web 登录密码。

    优先使用 password_hash；否则回退明文 password（兼容示例配置）。
    环境变量 EMA_WEB_PASSWORD 可覆盖明文密码。

    Args:
        web: Web 配置。
        password: 用户输入。

    Returns:
        是否通过。
    """
    if web.password_hash:
        return verify_password(password, web.password_hash)
    expected = os.environ.get("EMA_WEB_PASSWORD") or web.password
    if not expected:
        return False
    return hmac.compare_digest(password, expected)


def public_config_view(raw: Dict[str, Any]) -> Dict[str, Any]:
    """生成供前端展示的配置视图。

    Args:
        raw: 原始配置。

    Returns:
        前端可用的配置副本。
    """
    view = copy.deepcopy(raw)
    web = dict(view.get("web") or {})
    plain = bool(web.pop("password", None) or (raw.get("web") or {}).get("password"))
    web["has_password"] = bool(web.get("password_hash") or plain)
    view["web"] = web
    return view


def resolve_strategy(symbol: SymbolConfig, default: StrategyConfig) -> StrategyConfig:
    """获取标的最终生效策略。

    Args:
        symbol: 标的配置。
        default: 全局默认策略。

    Returns:
        标的级策略（若有）或默认策略。
    """
    return symbol.strategy or default
