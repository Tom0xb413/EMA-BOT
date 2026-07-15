"""配置加载单元测试。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from ema_bot.config import load_config


def _write_config(tmp_path: Path, payload: dict) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
    return path


def test_load_valid_config(tmp_path: Path) -> None:
    path = _write_config(
        tmp_path,
        {
            "strategy": {
                "fast_period": 50,
                "slow_period": 100,
                "intervals": ["4h", "8h", "1d"],
                "alert_on": "both",
            },
            "symbols": [
                {"name": "BTC", "exchange": "binance", "symbol": "BTCUSDT"},
            ],
            "notifiers": [
                {
                    "type": "wecom",
                    "enabled": True,
                    "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=abc",
                }
            ],
        },
    )
    cfg = load_config(path)
    assert cfg.strategy.fast_period == 50
    assert cfg.symbols[0].exchange == "binance"
    assert len(cfg.notifiers) == 1


def test_reject_invalid_exchange(tmp_path: Path) -> None:
    path = _write_config(
        tmp_path,
        {
            "symbols": [
                {"name": "X", "exchange": "unknown", "symbol": "X"},
            ],
            "notifiers": [
                {
                    "type": "wecom",
                    "enabled": True,
                    "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=abc",
                }
            ],
        },
    )
    with pytest.raises(ValueError, match="exchange"):
        load_config(path)


def test_reject_fast_ge_slow(tmp_path: Path) -> None:
    path = _write_config(
        tmp_path,
        {
            "strategy": {"fast_period": 100, "slow_period": 50},
            "symbols": [
                {"name": "BTC", "exchange": "binance", "symbol": "BTCUSDT"},
            ],
            "notifiers": [
                {
                    "type": "wecom",
                    "enabled": True,
                    "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=abc",
                }
            ],
        },
    )
    with pytest.raises(ValueError, match="快线周期"):
        load_config(path)
