from fastapi import FastAPI, Request, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
from sqlalchemy import text

from database import engine, Base, SessionLocal
from models import Person, ScheduleState
from config import config
from routers import auth, persons, schedule


def ensure_schedule_state_columns():
    """兼容旧库：为 schedule_state 补齐新增列。"""
    with engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(schedule_state)")).fetchall()
        existing_cols = {row[1] for row in rows}
        if "main_seq_index" not in existing_cols:
            conn.execute(text("ALTER TABLE schedule_state ADD COLUMN main_seq_index INTEGER DEFAULT 0"))
        if "auditor_main_index" not in existing_cols:
            conn.execute(text("ALTER TABLE schedule_state ADD COLUMN auditor_main_index INTEGER DEFAULT 0"))
        if "main_sequence" not in existing_cols:
            conn.execute(text("ALTER TABLE schedule_state ADD COLUMN main_sequence VARCHAR(500)"))
        if "weekend_seq_index" not in existing_cols:
            conn.execute(text("ALTER TABLE schedule_state ADD COLUMN weekend_seq_index INTEGER DEFAULT 0"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时创建表
    Base.metadata.create_all(bind=engine)
    ensure_schedule_state_columns()
    
    # 初始化默认人员（如果表为空）
    db = SessionLocal()
    try:
        if db.query(Person).count() == 0:
            default = [
                ("王茜", "both", 1),
                ("孙焱婧", "both", 2),
                ("李跃武", "both", 3),
                ("于光远", "forecaster", 4),
                ("陈沁晨", "forecaster", 5),
                ("肖宇", "forecaster", 6),
                ("林燕芬", "forecaster", 7),
                ("王晓浩", "forecaster", 8),
                ("雷亚莉", "forecaster", 9),
            ]
            for name, role, order in default:
                db.add(Person(name=name, role=role, sort_order=order, is_active=True))
            db.commit()
        
        # 初始化 ScheduleState（如果没有）
        if db.query(ScheduleState).count() == 0:
            db.add(ScheduleState(id=1))
            db.commit()
    finally:
        db.close()
    
    yield
    # 关闭时可以清理资源


app = FastAPI(title="排班系统", lifespan=lifespan)

# 静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 模板
templates = Jinja2Templates(directory="templates")

# 注册路由
app.include_router(auth.router, prefix="/api")
app.include_router(persons.router)
app.include_router(schedule.router)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    # 检查登录
    session = request.cookies.get("duty_session")
    if session != config.SESSION_SECRET:
        return RedirectResponse(url="/api/login", status_code=303)
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/favicon.ico")
async def favicon():
    return {"message": "no favicon"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=config.HOST, port=config.PORT, reload=True)
