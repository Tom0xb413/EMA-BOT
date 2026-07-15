"""Web 登录鉴权与配置 API 测试。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from ema_bot.config import hash_password, verify_password
from ema_bot.web.app import create_app


def _write_cfg(tmp_path: Path, password: str = "secret123", use_hash: bool = False) -> Path:
    web = {
        "enabled": True,
        "host": "127.0.0.1",
        "port": 8080,
        "secret_key": "test-secret-key",
    }
    if use_hash:
        web["password_hash"] = hash_password(password)
    else:
        web["password"] = password
    payload = {
        "scan_interval_seconds": 60,
        "log_level": "INFO",
        "state_file": str(tmp_path / "state.json"),
        "strategy": {
            "fast_period": 50,
            "slow_period": 100,
            "intervals": ["4h", "8h", "1d"],
            "alert_on": "both",
            "closed_candle_only": True,
        },
        "symbols": [
            {"name": "BTC", "exchange": "binance", "symbol": "BTCUSDT"},
        ],
        "notifiers": [
            {
                "type": "wecom",
                "enabled": True,
                "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=abc",
                "mention_all": False,
            }
        ],
        "web": web,
    }
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
    return path


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("hello")
    assert verify_password("hello", hashed)
    assert not verify_password("wrong", hashed)


def test_login_required_for_api(tmp_path: Path) -> None:
    cfg = _write_cfg(tmp_path)
    client = TestClient(create_app(str(cfg)))
    res = client.get("/api/config")
    assert res.status_code == 401


def test_login_and_get_config(tmp_path: Path) -> None:
    cfg = _write_cfg(tmp_path, password="mypass")
    client = TestClient(create_app(str(cfg)))
    bad = client.post("/login", data={"password": "wrong"})
    assert bad.status_code == 401

    ok = client.post("/login", data={"password": "mypass"}, follow_redirects=False)
    assert ok.status_code in (302, 303)

    res = client.get("/api/config")
    assert res.status_code == 200
    data = res.json()
    assert data["symbols"][0]["symbol"] == "BTCUSDT"
    assert "password" not in (data.get("web") or {})


def test_save_config_with_new_password(tmp_path: Path) -> None:
    cfg = _write_cfg(tmp_path, password="oldpass", use_hash=True)
    client = TestClient(create_app(str(cfg)))
    client.post("/login", data={"password": "oldpass"})

    payload = {
        "scan_interval_seconds": 90,
        "log_level": "INFO",
        "state_file": str(tmp_path / "state.json"),
        "strategy": {
            "fast_period": 20,
            "slow_period": 60,
            "intervals": ["4h", "1d"],
            "alert_on": "golden",
            "closed_candle_only": True,
        },
        "symbols": [
            {"name": "ETH", "exchange": "okx", "symbol": "ETH-USDT"},
        ],
        "notifiers": [
            {
                "type": "wecom",
                "enabled": True,
                "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xyz",
                "mention_all": False,
            }
        ],
        "web": {
            "enabled": True,
            "host": "127.0.0.1",
            "port": 8080,
            "new_password": "newpass",
        },
    }
    res = client.put("/api/config", json=payload)
    assert res.status_code == 200, res.text
    assert res.json()["ok"] is True

    saved = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    assert saved["scan_interval_seconds"] == 90
    assert saved["strategy"]["fast_period"] == 20
    assert "password" not in saved["web"]
    assert saved["web"]["password_hash"].startswith("pbkdf2_sha256$")

    client2 = TestClient(create_app(str(cfg)))
    assert client2.post("/login", data={"password": "oldpass"}).status_code == 401
    assert client2.post("/login", data={"password": "newpass"}, follow_redirects=False).status_code in (302, 303)
