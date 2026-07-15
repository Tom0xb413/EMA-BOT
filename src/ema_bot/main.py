"""EMA 均线交叉提醒机器人入口。

用法：
  python -m ema_bot.main --config config/config.yaml
  python -m ema_bot.main --config config/config.yaml --once

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from ema_bot.config import load_config
from ema_bot.exchanges import create_exchange_clients
from ema_bot.notifiers import build_notifiers
from ema_bot.scanner import AlertScanner
from ema_bot.state import StateStore


def setup_logging(level: str) -> None:
    """配置根日志。

    Args:
        level: 日志级别字符串。
    """
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析命令行参数。

    Args:
        argv: 参数列表，默认 sys.argv。

    Returns:
        解析结果。
    """
    parser = argparse.ArgumentParser(description="EMA 均线交叉提醒机器人")
    parser.add_argument(
        "--config",
        "-c",
        default="config/config.yaml",
        help="配置文件路径（默认 config/config.yaml）",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="只扫描一次后退出（适合 crontab）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """程序主入口。

    Args:
        argv: 可选命令行参数。

    Returns:
        进程退出码，0 表示成功。
    """
    args = parse_args(argv)
    config_path = Path(args.config)
    if not config_path.exists():
        example = Path("config/config.example.yaml")
        print(
            f"配置文件不存在: {config_path}\n"
            f"请先复制示例配置：cp {example} {config_path}",
            file=sys.stderr,
        )
        return 1

    config = load_config(config_path)
    setup_logging(config.log_level)
    logger = logging.getLogger("ema_bot")

    clients = create_exchange_clients()
    notifiers = build_notifiers(config)
    state = StateStore(config.state_file)
    scanner = AlertScanner(config, clients, notifiers, state)

    logger.info(
        "机器人启动：标的=%d，扫描间隔=%ss，推送器=%s",
        len(config.symbols),
        config.scan_interval_seconds,
        [n.name for n in notifiers],
    )

    if args.once:
        count = scanner.run_once()
        logger.info("单次扫描完成，推送 %d 条", count)
        return 0

    while True:
        started = time.time()
        try:
            count = scanner.run_once()
            logger.info("本轮扫描完成，推送 %d 条", count)
        except Exception as exc:  # noqa: BLE001
            logger.exception("本轮扫描异常: %s", exc)
        elapsed = time.time() - started
        sleep_for = max(1.0, config.scan_interval_seconds - elapsed)
        time.sleep(sleep_for)


if __name__ == "__main__":
    raise SystemExit(main())
