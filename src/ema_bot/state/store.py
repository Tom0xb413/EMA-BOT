"""本地状态持久化，用于交叉提醒去重。

同一标的 + 周期 + 交叉类型 + K 线开盘时间只提醒一次，
避免扫描任务重复推送。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Set

logger = logging.getLogger(__name__)


class StateStore:
    """JSON 文件状态存储。"""

    def __init__(self, path: str | Path) -> None:
        """初始化状态存储。

        Args:
            path: 状态文件路径。
        """
        self.path = Path(path)
        self._sent: Set[str] = set()
        self._load()

    def _load(self) -> None:
        """从磁盘加载已发送记录。"""
        if not self.path.exists():
            self._sent = set()
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._sent = set(data.get("sent_keys", []))
        except Exception as exc:  # noqa: BLE001
            logger.warning("状态文件损坏，将重建: %s", exc)
            self._sent = set()

    def save(self) -> None:
        """将已发送记录写回磁盘。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload: Dict[str, list] = {"sent_keys": sorted(self._sent)}
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def make_key(
        exchange: str,
        symbol: str,
        interval: str,
        cross_type: str,
        candle_open_time: int,
    ) -> str:
        """生成去重键。

        Args:
            exchange: 交易所。
            symbol: 交易对。
            interval: 周期。
            cross_type: 交叉类型。
            candle_open_time: K 线开盘时间毫秒。

        Returns:
            唯一键字符串。
        """
        return f"{exchange}:{symbol}:{interval}:{cross_type}:{candle_open_time}"

    def already_sent(self, key: str) -> bool:
        """判断该键是否已推送过。

        Args:
            key: 去重键。

        Returns:
            True 表示已发送。
        """
        return key in self._sent

    def mark_sent(self, key: str) -> None:
        """标记为已发送并落盘。

        Args:
            key: 去重键。
        """
        self._sent.add(key)
        # 简单裁剪，防止无限增长
        if len(self._sent) > 5000:
            trimmed = sorted(self._sent)[-3000:]
            self._sent = set(trimmed)
        self.save()
