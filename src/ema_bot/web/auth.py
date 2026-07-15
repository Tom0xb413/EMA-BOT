"""Web 登录会话鉴权。

通过签名 Cookie Session 保持登录态，保护配置读写接口。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, HTTPException, Request, status

SESSION_AUTH_KEY = "authenticated"


def is_authenticated(request: Request) -> bool:
    """判断当前请求是否已登录。

    Args:
        request: FastAPI 请求对象。

    Returns:
        已登录返回 True。
    """
    return bool(request.session.get(SESSION_AUTH_KEY))


def login_user(request: Request) -> None:
    """写入登录会话。

    Args:
        request: FastAPI 请求对象。
    """
    request.session[SESSION_AUTH_KEY] = True


def logout_user(request: Request) -> None:
    """清除登录会话。

    Args:
        request: FastAPI 请求对象。
    """
    request.session.clear()


def require_login(request: Request) -> None:
    """依赖注入：未登录时抛出 401。

    Args:
        request: FastAPI 请求对象。

    Raises:
        HTTPException: 未登录。
    """
    if not is_authenticated(request):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或会话已过期",
        )


def optional_login_redirect() -> Callable:
    """占位：页面路由自行处理重定向。"""
    return require_login
