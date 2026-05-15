from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Request, Response, Form, HTTPException, Depends
from fastapi.responses import RedirectResponse, HTMLResponse
from jinja2 import Template
from config import config

router = APIRouter()

LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>排班系统登录</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f7fa;
            display: flex;
            justify-content: center;
            align-items: center;
            height: 100vh;
            margin: 0;
        }
        .login-box {
            background: white;
            padding: 40px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
            width: 320px;
        }
        h2 { margin-top: 0; color: #333; text-align: center; }
        input[type="password"] {
            width: 100%;
            padding: 12px;
            margin: 16px 0;
            border: 1px solid #ddd;
            border-radius: 6px;
            font-size: 14px;
            box-sizing: border-box;
        }
        button {
            width: 100%;
            padding: 12px;
            background: #4a90d9;
            color: white;
            border: none;
            border-radius: 6px;
            font-size: 16px;
            cursor: pointer;
        }
        button:hover { background: #3a7bc8; }
        .error { color: #e74c3c; text-align: center; margin-top: 12px; font-size: 14px; }
    </style>
</head>
<body>
    <div class="login-box">
        <h2>🔐 排班系统登录</h2>
        <form method="post" action="/api/login">
            <input type="password" name="password" placeholder="请输入管理密码" required autofocus>
            <button type="submit">登录</button>
        </form>
        {% if error %}
        <div class="error">{{ error }}</div>
        {% endif %}
    </div>
</body>
</html>
"""


def verify_session(request: Request):
    """验证登录 session"""
    session = request.cookies.get("duty_session")
    if session != config.SESSION_SECRET:
        raise HTTPException(status_code=401, detail="未登录")
    return True


@router.get("/login", response_class=HTMLResponse)
async def login_page(error: str = None):
    template = Template(LOGIN_TEMPLATE)
    return HTMLResponse(template.render(error=error))


@router.post("/login")
async def do_login(response: Response, password: str = Form(...)):
    if password != config.ADMIN_PASSWORD:
        template = Template(LOGIN_TEMPLATE)
        return HTMLResponse(template.render(error="密码错误"), status_code=401)
    
    response = RedirectResponse(url="/", status_code=303)
    expires = datetime.now(timezone.utc) + timedelta(days=7)
    response.set_cookie(
        key="duty_session",
        value=config.SESSION_SECRET,
        expires=expires,
        httponly=True,
        path="/"
    )
    return response


@router.post("/logout")
async def do_logout(response: Response):
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("duty_session")
    return response
