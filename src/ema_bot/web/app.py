"""FastAPI Web 配置后台应用。

提供登录页、配置页，以及受密码保护的配置读写 API。

@author Tom
@since 2026-07-15
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from ema_bot.config import (
    SUPPORTED_ALERT_ON,
    SUPPORTED_EXCHANGES,
    SUPPORTED_INTERVALS,
    check_web_password,
    load_config,
    load_raw_config,
    public_config_view,
    save_config,
)
from ema_bot.web.auth import is_authenticated, login_user, logout_user, require_login

WEB_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"


def create_app(config_path: str = "config/config.yaml") -> FastAPI:
    """创建 Web 应用实例。

    Args:
        config_path: 机器人配置文件路径。

    Returns:
        配置完成的 FastAPI 应用。
    """
    cfg_path = str(Path(config_path))
    # 启动时尽量加载；若仅有示例配置也可启动，登录时再读最新文件
    try:
        boot = load_config(cfg_path, require_web_auth=False)
        secret_key = boot.web.secret_key or "dev-insecure-secret"
    except Exception:
        secret_key = "dev-insecure-secret"

    app = FastAPI(title="EMA Bot 配置中心", docs_url=None, redoc_url=None)
    app.add_middleware(
        SessionMiddleware,
        secret_key=secret_key,
        session_cookie="ema_bot_session",
        same_site="lax",
        https_only=False,
        max_age=60 * 60 * 12,
    )
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    templates = Jinja2Templates(directory=str(TEMPLATE_DIR))
    app.state.config_path = cfg_path
    app.state.templates = templates

    @app.get("/", response_class=HTMLResponse)
    async def root(request: Request) -> HTMLResponse:
        """根路径：已登录进配置页，否则进登录页。"""
        if is_authenticated(request):
            return RedirectResponse(url="/config", status_code=302)
        return RedirectResponse(url="/login", status_code=302)

    @app.get("/login", response_class=HTMLResponse)
    async def login_page(request: Request) -> HTMLResponse:
        """渲染登录页。"""
        if is_authenticated(request):
            return RedirectResponse(url="/config", status_code=302)
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": None},
        )

    @app.post("/login")
    async def login_submit(
        request: Request,
        password: str = Form(...),
    ):
        """处理登录表单。"""
        try:
            app_cfg = load_config(app.state.config_path, require_web_auth=False)
        except FileNotFoundError:
            return templates.TemplateResponse(
                request,
                "login.html",
                {"error": "配置文件不存在，请先复制 config.example.yaml"},
                status_code=400,
            )
        except Exception as exc:  # noqa: BLE001
            return templates.TemplateResponse(
                request,
                "login.html",
                {"error": f"配置加载失败: {exc}"},
                status_code=400,
            )

        if not check_web_password(app_cfg.web, password):
            return templates.TemplateResponse(
                request,
                "login.html",
                {"error": "密码错误"},
                status_code=401,
            )
        login_user(request)
        return RedirectResponse(url="/config", status_code=303)

    @app.post("/logout")
    async def logout(request: Request):
        """退出登录。"""
        logout_user(request)
        return RedirectResponse(url="/login", status_code=303)

    @app.get("/config", response_class=HTMLResponse)
    async def config_page(request: Request) -> HTMLResponse:
        """渲染配置管理页。"""
        if not is_authenticated(request):
            return RedirectResponse(url="/login", status_code=302)
        return templates.TemplateResponse(
            request,
            "config.html",
            {
                "exchanges": sorted(SUPPORTED_EXCHANGES),
                "intervals": sorted(
                    SUPPORTED_INTERVALS,
                    key=lambda x: (
                        {"m": 1, "h": 2, "d": 3, "w": 4}[x[-1]],
                        int(x[:-1]),
                    ),
                ),
                "alert_on_options": sorted(SUPPORTED_ALERT_ON),
            },
        )

    @app.get("/api/config")
    async def api_get_config(request: Request, _: None = Depends(require_login)) -> Dict[str, Any]:
        """获取当前配置（供前端编辑）。"""
        raw = load_raw_config(app.state.config_path)
        return public_config_view(raw)

    @app.put("/api/config")
    async def api_put_config(
        request: Request,
        _: None = Depends(require_login),
    ) -> JSONResponse:
        """保存配置。"""
        body = await request.json()
        if not isinstance(body, dict):
            return JSONResponse({"ok": False, "error": "请求体必须是 JSON 对象"}, status_code=400)
        try:
            # 保留已有 secret_key / password_hash，除非前端显式改密
            current = load_raw_config(app.state.config_path)
            current_web = dict(current.get("web") or {})
            incoming_web = dict(body.get("web") or {})
            merged_web = {
                **current_web,
                "enabled": bool(incoming_web.get("enabled", current_web.get("enabled", True))),
                "host": str(incoming_web.get("host", current_web.get("host", "127.0.0.1"))),
                "port": int(incoming_web.get("port", current_web.get("port", 8080))),
            }
            # secret_key：允许前端修改；空则保留旧值
            new_secret = str(incoming_web.get("secret_key") or "").strip()
            if new_secret:
                merged_web["secret_key"] = new_secret
            elif current_web.get("secret_key"):
                merged_web["secret_key"] = current_web["secret_key"]

            new_password = str(incoming_web.get("new_password") or "").strip()
            if new_password:
                merged_web["new_password"] = new_password
            body["web"] = merged_web
            save_config(app.state.config_path, body)
        except Exception as exc:  # noqa: BLE001
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        return JSONResponse({"ok": True, "message": "配置已保存"})

    @app.get("/api/meta")
    async def api_meta(_: None = Depends(require_login)) -> Dict[str, Any]:
        """返回可选枚举，供前端下拉使用。"""
        return {
            "exchanges": sorted(SUPPORTED_EXCHANGES),
            "intervals": sorted(SUPPORTED_INTERVALS),
            "alert_on": sorted(SUPPORTED_ALERT_ON),
        }

    return app
