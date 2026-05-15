# 排班系统（Duty Scheduler）

一个基于 FastAPI + SQLite 的值班排班系统，支持：

- 日历化查看排班结果
- 多列表拖拽排序（审核人员、审核客串、预报人员、节假日顺序）
- 自动生成排班
- 节假日/调休识别
- Excel 导出（简表）
- 主班统计（平日/双休日/节假日）

---

## 1. 技术栈

- 后端：`FastAPI`、`SQLAlchemy`
- 前端：`Jinja2` + 原生 JS + CSS
- 数据库：`SQLite`
- 节假日数据：`holiday-cn`（主）+ `timor.tech`（备）+ 内置兜底
- 导出：`openpyxl`

---

## 2. 目录结构

```text
duty-scheduler/
├── main.py                 # 应用入口
├── config.py               # 配置项与默认名单
├── database.py             # 数据库连接与会话
├── models.py               # 数据模型
├── routers/
│   ├── auth.py             # 登录/登出/会话校验
│   ├── persons.py          # 人员管理接口
│   └── schedule.py         # 排班生成、查询、Excel 导出
├── scheduler/
│   ├── core.py             # 排班核心算法
│   └── holidays.py         # 节假日获取与判定
├── templates/
│   └── index.html          # 页面模板与前端逻辑
├── static/
│   └── style.css           # 页面样式
└── requirements.txt
```

---

## 3. 安装与启动

### 3.1 安装依赖

```bash
pip install -r requirements.txt
```

### 3.2 启动服务

```bash
python main.py
```

默认地址：`http://127.0.0.1:8000`（或 `http://localhost:8000`）

---

## 4. 登录与配置

系统使用 Cookie 会话登录，默认账号逻辑：

- 登录入口：`/api/login`
- 默认密码：`admin123`

可通过环境变量覆盖：

- `DUTY_PASSWORD`：管理密码
- `DUTY_SECRET`：会话签名值

示例：

```bash
export DUTY_PASSWORD="your_password"
export DUTY_SECRET="your_secret"
python main.py
```

---

## 5. 主要功能说明

## 5.1 人员管理（可拖拽）

页面左侧提供 4 个可拖拽列表：

1. `审核人员`
2. `审核客串人员排序`
3. `预报人员`
4. `节假日排班顺序`

每个列表都支持：

- 拖拽上下排序
- 新增人员
- 删除人员
- 一键重置默认顺序

## 5.2 排班生成

点击“生成排班”后，系统根据当前页面顺序和日期范围生成排班，并写入数据库。

## 5.3 日历与图例

日历中显示每日：

- 主班
- 副班
- 审核人员

并通过底色区分：

- 平日
- 双休日
- 节假日

## 5.4 主班统计

页面自动统计每位人员主班次数，按：

- 平日主班
- 双休日主班
- 节假日主班
- 合计

## 5.5 Excel 导出

导出为简表，字段固定为：

- `日期`
- `星期`
- `上海班`（预报主班）
- `长三角班`（预报副班）

---

## 6. 节假日数据来源与策略

节假日按年份获取，优先级如下：

1. 本地数据库缓存（`holiday_cache`）
2. `holiday-cn` 在线数据（主）
3. `timor.tech` 在线数据（备）
4. 内置兜底数据

核心判定函数在 `scheduler/holidays.py`：

- `is_holiday(...)`：是否节假日
- `is_workday(...)`：是否工作日（含调休）

---

## 7. 数据库与兼容

首次启动会自动建表，并初始化默认人员与状态记录。  
系统包含旧库兼容逻辑，启动时会自动补齐 `schedule_state` 缺失字段（见 `main.py`）。

默认数据库：

- `sqlite:///./duty_scheduler.db`

可在 `config.py` 中调整。

---

## 8. 常见问题

### Q1：修改了排序但排班没变化？

请确认已点击“生成排班”，系统会基于当前页面顺序重新计算并覆盖该日期范围结果。

### Q2：节假日识别不准确？

先检查网络是否可访问外部节假日源；若无法访问会走缓存或内置数据。

### Q3：登录后被重定向到登录页？

检查：

- Cookie 是否被浏览器拦截
- `DUTY_SECRET` 是否在多进程/多实例间一致

---

## 9. 开发建议

- 调整排班逻辑：优先修改 `scheduler/core.py`
- 调整节假日策略：修改 `scheduler/holidays.py`
- 调整页面交互：修改 `templates/index.html`
- 调整样式：修改 `static/style.css`

