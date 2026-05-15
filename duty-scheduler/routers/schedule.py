import io
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Optional

from database import get_db
from models import ScheduleRecord, ScheduleState, Person
from routers.auth import verify_session
from scheduler.holidays import get_holidays, is_workday as holiday_is_workday
from scheduler.core import generate_schedule, PersonInfo, ScheduleResult

router = APIRouter(prefix="/api/schedule", dependencies=[Depends(verify_session)])


class GenerateRequest(BaseModel):
    start_date: date
    end_date: date
    auditor_order: Optional[List[str]] = None
    cameo_order: Optional[List[str]] = None
    forecast_order: Optional[List[str]] = None
    holiday_order: Optional[List[str]] = None


class ScheduleDayOut(BaseModel):
    date: date
    main_duty: str
    deputy_duty: str
    auditor: str
    is_holiday: bool
    is_workday: bool
    weekday: int

    class Config:
        from_attributes = True


@router.post("/generate")
async def generate(req: GenerateRequest, db: Session = Depends(get_db)):
    if req.start_date > req.end_date:
        raise HTTPException(status_code=400, detail="起始日期不能大于结束日期")
    
    # 获取人员
    persons = db.query(Person).all()
    person_infos = [PersonInfo(name=p.name, role=p.role, is_active=p.is_active) for p in persons]
    
    # 获取节假日
    years_needed = set()
    d = req.start_date
    while d <= req.end_date:
        years_needed.add(d.year)
        d = date.fromordinal(d.toordinal() + 1)
    
    holiday_dict = {}
    for year in years_needed:
        year_holidays = get_holidays(db, year)
        holiday_dict.update(year_holidays)
    
    has_custom_order = bool(req.auditor_order) or bool(req.cameo_order) or bool(req.forecast_order) or bool(req.holiday_order)

    # 获取历史状态（如果本次传入自定义顺序，则从头开始，不沿用旧索引）
    state_obj = db.query(ScheduleState).first()
    state = None
    if state_obj and not has_custom_order:
        state = {
            'last_date': state_obj.last_date,
            'last_deputy': state_obj.last_deputy,
            'holiday_index': state_obj.holiday_index,
            'auditor_base_date': state_obj.auditor_base_date,
            'main_seq_index': state_obj.main_seq_index,
            'weekend_seq_index': state_obj.weekend_seq_index,
        }
    
    # 生成排班
    custom_orders = {
        "auditor_order": req.auditor_order,
        "cameo_order": req.cameo_order,
        "forecast_order": req.forecast_order,
        "holiday_order": req.holiday_order,
    }
    try:
        result = generate_schedule(
            req.start_date,
            req.end_date,
            person_infos,
            holiday_dict,
            state,
            custom_orders
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # 保存排班记录（先删除旧记录）
    db.query(ScheduleRecord).filter(
        ScheduleRecord.date >= req.start_date,
        ScheduleRecord.date <= req.end_date
    ).delete(synchronize_session=False)
    db.commit()
    
    for day in result.days:
        record = ScheduleRecord(
            date=day.date,
            main_duty=day.main_duty,
            deputy_duty=day.deputy_duty,
            auditor=day.auditor,
            is_holiday=day.is_holiday
        )
        db.add(record)
    db.commit()
    
    # 更新状态
    if state_obj is None:
        state_obj = ScheduleState()
        db.add(state_obj)
    
    state_obj.last_date = req.end_date
    state_obj.last_deputy = result.last_deputy
    state_obj.holiday_index = result.holiday_index
    state_obj.auditor_base_date = result.auditor_base_date
    state_obj.main_seq_index = result.main_seq_index
    state_obj.weekend_seq_index = result.weekend_seq_index
    db.commit()
    
    return {
        "message": "排班生成成功",
        "count": len(result.days),
        "start_date": req.start_date,
        "end_date": req.end_date
    }


@router.get("", response_model=List[ScheduleDayOut])
async def get_schedule(
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db)
):
    years_needed = set()
    d = start_date
    while d <= end_date:
        years_needed.add(d.year)
        d = date.fromordinal(d.toordinal() + 1)

    holiday_dict = {}
    for year in years_needed:
        holiday_dict.update(get_holidays(db, year))

    records = db.query(ScheduleRecord).filter(
        ScheduleRecord.date >= start_date,
        ScheduleRecord.date <= end_date
    ).order_by(ScheduleRecord.date).all()
    
    return [
        {
            "date": r.date,
            "main_duty": r.main_duty,
            "deputy_duty": r.deputy_duty,
            "auditor": r.auditor,
            "is_holiday": r.is_holiday,
            "is_workday": (not r.is_holiday) and holiday_is_workday(holiday_dict, r.date),
            "weekday": r.date.weekday()
        }
        for r in records
    ]


@router.get("/excel")
async def export_excel(
    start_date: date = Query(...),
    end_date: date = Query(...),
    db: Session = Depends(get_db)
):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    
    records = db.query(ScheduleRecord).filter(
        ScheduleRecord.date >= start_date,
        ScheduleRecord.date <= end_date
    ).order_by(ScheduleRecord.date).all()
    
    if not records:
        raise HTTPException(status_code=404, detail="该时间段无排班数据")
    
    wb = Workbook()

    ws1 = wb.active
    ws1.title = "排班表"

    headers1 = ["日期", "星期", "上海班", "长三角班"]
    ws1.append(headers1)

    weekday_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

    for r in records:
        date_str = f"{r.date.year}/{r.date.month}/{r.date.day}"
        ws1.append([
            date_str,
            weekday_names[r.date.weekday()],
            r.main_duty,
            r.deputy_duty
        ])

    header_fill = PatternFill(start_color="4a90d9", end_color="4a90d9", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws1[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    ws1.column_dimensions['A'].width = 14
    ws1.column_dimensions['B'].width = 10
    ws1.column_dimensions['C'].width = 14
    ws1.column_dimensions['D'].width = 14

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    from urllib.parse import quote
    filename_utf8 = f"排班表_{start_date.strftime('%Y%m%d')}_{end_date.strftime('%Y%m%d')}.xlsx"

    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename_utf8)}"
        }
    )
