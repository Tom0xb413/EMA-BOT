"""企业微信群机器人推送。

文档：https://developer.work.weixin.qq.com/document/path/91770
通过 Webhook POST markdown/text 消息，无需企业应用权限。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

import logging
from typing import Any, Dict

import requests

from ema_bot.notifiers.base import AlertMessage, Notifier, format_markdown

logger = logging.getLogger(__name__)


class WeComNotifier(Notifier):
    """企业微信机器人推送器。"""

    name = "wecom"

    def __init__(
        self,
        webhook_url: str,
        mention_all: bool = False,
        session: requests.Session | None = None,
        timeout: int = 10,
    ) -> None:
        """初始化企业微信推送器。

        Args:
            webhook_url: 群机器人 Webhook 完整 URL。
            mention_all: 是否在 text 兜底消息中 @所有人。
            session: 可选 HTTP Session。
            timeout: 请求超时秒数。
        """
        self.webhook_url = webhook_url
        self.mention_all = mention_all
        self.session = session or requests.Session()
        self.timeout = timeout

    def send(self, message: AlertMessage) -> None:
        """发送 markdown 提醒；失败时降级为 text。

        Args:
            message: 提醒内容。

        Raises:
            RuntimeError: 企业微信接口返回错误时抛出。
        """
        payload: Dict[str, Any] = {
            "msgtype": "markdown",
            "markdown": {"content": format_markdown(message)},
        }
        try:
            self._post(payload)
            return
        except Exception as exc:  # noqa: BLE001
            logger.warning("企业微信 markdown 推送失败，降级 text: %s", exc)

        text_payload: Dict[str, Any] = {
            "msgtype": "text",
            "text": {
                "content": message.to_text(),
            },
        }
        if self.mention_all:
            text_payload["text"]["mentioned_list"] = ["@all"]
        self._post(text_payload)

    def _post(self, payload: Dict[str, Any]) -> None:
        """向 Webhook 发送 JSON。

        Args:
            payload: 企业微信消息体。

        Raises:
            RuntimeError: HTTP 失败或 errcode 非 0。
        """
        response = self.session.post(
            self.webhook_url, json=payload, timeout=self.timeout
        )
        response.raise_for_status()
        data = response.json()
        if int(data.get("errcode", -1)) != 0:
            raise RuntimeError(f"企业微信推送失败: {data}")
        logger.info("企业微信推送成功")
