"""推送器包。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from typing import List

from ema_bot.config import AppConfig, WeComNotifierConfig
from ema_bot.notifiers.base import AlertMessage, Notifier
from ema_bot.notifiers.wecom import WeComNotifier

__all__ = ["AlertMessage", "Notifier", "WeComNotifier", "build_notifiers"]


def build_notifiers(config: AppConfig) -> List[Notifier]:
    """根据配置构建已启用的推送器列表。

    Args:
        config: 应用配置。

    Returns:
        Notifier 实例列表。
    """
    notifiers: List[Notifier] = []
    for item in config.notifiers:
        if not item.enabled:
            continue
        if isinstance(item, WeComNotifierConfig):
            notifiers.append(
                WeComNotifier(
                    webhook_url=item.webhook_url,
                    mention_all=item.mention_all,
                )
            )
    return notifiers
