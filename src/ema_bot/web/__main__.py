"""Web 配置界面启动入口。

用法：
  python -m ema_bot.web --config config/config.yaml

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import uvicorn

from ema_bot.config import load_config
from ema_bot.web.app import create_app


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """解析命令行参数。

    Args:
        argv: 参数列表。

    Returns:
        解析结果。
    """
    parser = argparse.ArgumentParser(description="EMA Bot Web 配置界面")
    parser.add_argument(
        "--config",
        "-c",
        default="config/config.yaml",
        help="配置文件路径",
    )
    parser.add_argument("--host", default=None, help="覆盖配置中的监听地址")
    parser.add_argument("--port", type=int, default=None, help="覆盖配置中的端口")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """启动 Web 服务。

    Args:
        argv: 可选命令行参数。

    Returns:
        进程退出码。
    """
    args = parse_args(argv)
    config_path = Path(args.config)
    if not config_path.exists():
        example = Path("config/config.example.yaml")
        print(
            f"配置文件不存在: {config_path}\n请先执行: cp {example} {config_path}",
            file=sys.stderr,
        )
        return 1

    app_cfg = load_config(config_path, require_web_auth=True)
    if not app_cfg.web.enabled:
        print("web.enabled=false，未启动配置界面", file=sys.stderr)
        return 1

    logging.basicConfig(
        level=getattr(logging, app_cfg.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )

    host = args.host or app_cfg.web.host
    port = args.port or app_cfg.web.port
    app = create_app(str(config_path))
    print(f"EMA Bot 配置界面: http://{host}:{port}/login")
    uvicorn.run(app, host=host, port=port, log_level=app_cfg.log_level.lower())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
