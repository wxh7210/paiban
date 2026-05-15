from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from config import config
from scheduler.holidays import is_holiday


CAMEO_SLOT = "审核客串"


@dataclass
class PersonInfo:
    name: str
    role: str  # 'auditor', 'forecaster', 'both'
    is_active: bool = True


@dataclass
class ScheduleDay:
    date: date
    main_duty: str
    deputy_duty: str
    auditor: str
    is_holiday: bool = False


@dataclass
class ScheduleResult:
    days: List[ScheduleDay] = field(default_factory=list)
    last_deputy: Optional[str] = None
    holiday_index: int = 0
    auditor_base_date: Optional[date] = None
    counters: Dict[str, Dict[str, int]] = field(default_factory=dict)
    main_seq_index: int = 0
    weekend_seq_index: int = 0


def _normalize_order(order: Optional[List[str]], allowed: List[str], fallback: List[str]) -> List[str]:
    if order:
        valid = [n for n in order if n in allowed]
        missing = [n for n in fallback if n in allowed and n not in valid]
        merged = valid + missing
        if merged:
            return merged
    return [n for n in fallback if n in allowed]


def _build_week_list(start_date: date, end_date: date) -> List[date]:
    week_starts = []
    cursor = start_date - timedelta(days=start_date.weekday())
    while cursor <= end_date:
        week_starts.append(cursor)
        cursor += timedelta(days=7)
    return week_starts


def _next_cameo_person(auditor_order: List[str], cameo_idx: int, current_auditor: str) -> Tuple[str, int]:
    total = len(auditor_order)
    for _ in range(total * 2):
        candidate = auditor_order[cameo_idx % total]
        cameo_idx += 1
        if candidate == current_auditor:
            continue
        return candidate, cameo_idx
    raise ValueError("审核客串无法生成（审核顺序异常）")


def _next_holiday_main(holiday_order: List[str], holiday_idx: int, current_auditor: str) -> Tuple[str, int]:
    total = len(holiday_order)
    for _ in range(total * 2):
        candidate = holiday_order[holiday_idx % total]
        holiday_idx += 1
        if candidate == current_auditor:
            continue
        return candidate, holiday_idx
    raise ValueError("节假日主班无法生成（与审核冲突）")


def _next_main_from_forecast_order(
    forecast_order: List[str],
    main_idx: int,
    cameo_idx: int,
    auditor_order: List[str],
    auditor: str,
    previous_main: Optional[str],
) -> Tuple[str, int, int]:
    total = len(forecast_order)
    for _ in range(total * 2):
        slot = forecast_order[main_idx % total]
        next_main_idx = main_idx + 1
        next_cameo_idx = cameo_idx

        if slot == CAMEO_SLOT:
            candidate, next_cameo_idx = _next_cameo_person(auditor_order, cameo_idx, auditor)
        else:
            candidate = slot

        if candidate == auditor:
            main_idx = next_main_idx
            cameo_idx = next_cameo_idx
            continue
        if previous_main and candidate == previous_main:
            main_idx = next_main_idx
            cameo_idx = next_cameo_idx
            continue
        return candidate, next_main_idx, next_cameo_idx
    raise ValueError("主班无法满足规则（连续主班/审核冲突）")


def generate_schedule(
    start_date: date,
    end_date: date,
    persons: List[PersonInfo],
    holiday_dict: Dict,
    state: Optional[Dict] = None,
    custom_orders: Optional[Dict] = None
) -> ScheduleResult:
    if custom_orders is None:
        custom_orders = {}

    # 以界面提交的顺序为准，不被历史数据库角色/启用状态静默过滤
    requested_auditor_order = [n for n in (custom_orders.get("auditor_order") or []) if n]
    requested_forecast_order = [n for n in (custom_orders.get("forecast_order") or custom_orders.get("weekday_main_order") or []) if n]
    requested_cameo_order = [n for n in (custom_orders.get("cameo_order") or []) if n]
    requested_holiday_order = [n for n in (custom_orders.get("holiday_order") or []) if n]

    auditor_order = requested_auditor_order if requested_auditor_order else config.DEFAULT_AUDITORS[:]
    forecast_order = requested_forecast_order if requested_forecast_order else config.DEFAULT_FORECASTERS[:]
    cameo_order = requested_cameo_order if requested_cameo_order else auditor_order[:]
    holiday_order = requested_holiday_order if requested_holiday_order else config.DEFAULT_HOLIDAY_ORDER[:]

    if not auditor_order:
        raise ValueError("审核顺序不能为空")
    if not forecast_order:
        raise ValueError("预报顺序不能为空")
    if len(auditor_order) < 3:
        raise ValueError("至少需要3名审核人员")
    if len(cameo_order) < 3:
        raise ValueError("审核客串人员排序至少需要3人")
    if forecast_order.count(CAMEO_SLOT) < 2:
        raise ValueError("预报顺序至少包含2个“审核客串”位置")
    if not holiday_order:
        raise ValueError("节假日排班顺序不能为空")

    if state and state.get("auditor_base_date"):
        auditor_base_date = state["auditor_base_date"]
    else:
        auditor_base_date = start_date - timedelta(days=start_date.weekday())

    main_idx = int(state.get("main_seq_index", 0)) if state else 0
    cameo_idx = int(state.get("weekend_seq_index", 0)) if state else 0
    holiday_idx = int(state.get("holiday_index", 0)) if state else 0
    previous_main = state.get("last_deputy") if state else None

    week_starts = _build_week_list(start_date, end_date)
    auditor_by_week = {
        wk: auditor_order[((wk - auditor_base_date).days // 7) % len(auditor_order)]
        for wk in week_starts
    }

    daily_main: Dict[date, str] = {}
    is_holiday_map: Dict[date, bool] = {}
    current_date = start_date
    while current_date <= end_date:
        week_start = current_date - timedelta(days=current_date.weekday())
        current_auditor = auditor_by_week[week_start]
        day_is_holiday = is_holiday(holiday_dict, current_date)
        is_holiday_map[current_date] = day_is_holiday
        if day_is_holiday:
            # 节假日主班使用独立顺序，且允许与前一天主班相同
            main, holiday_idx = _next_holiday_main(holiday_order, holiday_idx, current_auditor)
        else:
            main, main_idx, cameo_idx = _next_main_from_forecast_order(
                forecast_order, main_idx, cameo_idx, cameo_order, current_auditor, previous_main
            )

        daily_main[current_date] = main
        previous_main = main
        current_date += timedelta(days=1)

    schedule_days = []
    forecast_real_names = [n for n in forecast_order if n != CAMEO_SLOT]
    counter_names = sorted(set(forecast_real_names + auditor_order + cameo_order + holiday_order))
    counters = {
        name: {"weekday_main": 0, "weekday_deputy": 0, "weekend": 0, "holiday": 0}
        for name in counter_names
    }

    current_date = start_date
    while current_date <= end_date:
        week_start = current_date - timedelta(days=current_date.weekday())
        current_auditor = auditor_by_week[week_start]
        main = daily_main[current_date]
        current_is_holiday = is_holiday_map[current_date]
        is_weekend = current_date.weekday() >= 5

        if current_is_holiday or is_weekend:
            deputy = main
            if current_is_holiday:
                counters[main]["holiday"] += 1
            else:
                counters[main]["weekend"] += 1
        else:
            next_day = current_date + timedelta(days=1)
            deputy = daily_main[next_day] if next_day in daily_main else main
            counters[main]["weekday_main"] += 1
            if deputy != main and deputy in counters:
                counters[deputy]["weekday_deputy"] += 1

        schedule_days.append(
            ScheduleDay(
                date=current_date,
                main_duty=main,
                deputy_duty=deputy,
                auditor=current_auditor,
                is_holiday=current_is_holiday,
            )
        )
        current_date += timedelta(days=1)

    return ScheduleResult(
        days=schedule_days,
        last_deputy=schedule_days[-1].deputy_duty if schedule_days else None,
        holiday_index=holiday_idx,
        auditor_base_date=auditor_base_date,
        counters=counters,
        main_seq_index=main_idx,
        weekend_seq_index=cameo_idx,
    )
