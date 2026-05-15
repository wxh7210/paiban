import requests
from datetime import date
from typing import Dict, Optional
from sqlalchemy.orm import Session
from models import HolidayCache

# 主要数据源：GitHub holiday-cn
HOLIDAY_CN_URL = "https://raw.githubusercontent.com/NateScarlet/holiday-cn/master/{year}.json"
# 备用数据源
timor_API_URL = "https://timor.tech/api/holiday/year/{year}"


def fetch_holidays_holiday_cn(year: int) -> Optional[Dict]:
    """从 holiday-cn 获取节假日数据"""
    try:
        url = HOLIDAY_CN_URL.format(year=year)
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        # 转换为统一格式: {date_str: {"name": str, "holiday": bool, "wage": int}}
        result = {}
        for day in data.get("days", []):
            d = day["date"]
            result[d] = {
                "name": day["name"],
                "holiday": day.get("isOffDay", True),
                "wage": 1,
            }
        return result
    except Exception as e:
        print(f"[WARN] holiday-cn 获取 {year} 年节假日失败: {e}")
    return None


def fetch_holidays_timor(year: int) -> Optional[Dict]:
    """从 timor.tech 获取节假日数据"""
    try:
        url = timor_API_URL.format(year=year)
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") == 0:
            return data.get("holiday", {})
    except Exception as e:
        print(f"[WARN] timor 获取 {year} 年节假日失败: {e}")
    return None


def get_builtin_holidays(year: int) -> Dict:
    """内置节假日数据（fallback），覆盖近几年的主要节假日"""
    # 2026年中国节假日（基于国务院发布的安排）
    builtin_2026 = {
        "2026-01-01": {"name": "元旦", "holiday": True, "wage": 1},
        "2026-01-02": {"name": "元旦", "holiday": True, "wage": 1},
        "2026-01-03": {"name": "元旦", "holiday": True, "wage": 1},
        "2026-01-04": {"name": "元旦调休", "holiday": False, "wage": 1},
        "2026-02-17": {"name": "春节调休", "holiday": False, "wage": 1},
        "2026-02-18": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-19": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-20": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-21": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-22": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-23": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-24": {"name": "春节", "holiday": True, "wage": 1},
        "2026-02-25": {"name": "春节调休", "holiday": False, "wage": 1},
        "2026-04-04": {"name": "清明节", "holiday": True, "wage": 1},
        "2026-04-05": {"name": "清明节", "holiday": True, "wage": 1},
        "2026-04-06": {"name": "清明节", "holiday": True, "wage": 1},
        "2026-05-01": {"name": "劳动节", "holiday": True, "wage": 1},
        "2026-05-02": {"name": "劳动节", "holiday": True, "wage": 1},
        "2026-05-03": {"name": "劳动节", "holiday": True, "wage": 1},
        "2026-05-04": {"name": "劳动节", "holiday": True, "wage": 1},
        "2026-05-05": {"name": "劳动节", "holiday": True, "wage": 1},
        "2026-05-06": {"name": "劳动节调休", "holiday": False, "wage": 1},
        "2026-06-19": {"name": "端午节", "holiday": True, "wage": 1},
        "2026-06-20": {"name": "端午节", "holiday": True, "wage": 1},
        "2026-06-21": {"name": "端午节", "holiday": True, "wage": 1},
        "2026-06-22": {"name": "端午节调休", "holiday": False, "wage": 1},
        "2026-09-03": {"name": "抗战胜利日", "holiday": True, "wage": 1},
        "2026-09-04": {"name": "抗战胜利日", "holiday": True, "wage": 1},
        "2026-09-05": {"name": "抗战胜利日", "holiday": True, "wage": 1},
        "2026-09-06": {"name": "抗战胜利日调休", "holiday": False, "wage": 1},
        "2026-09-25": {"name": "中秋节", "holiday": True, "wage": 1},
        "2026-09-26": {"name": "中秋节", "holiday": True, "wage": 1},
        "2026-09-27": {"name": "中秋节", "holiday": True, "wage": 1},
        "2026-10-01": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-02": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-03": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-04": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-05": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-06": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-07": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-08": {"name": "国庆节", "holiday": True, "wage": 1},
        "2026-10-10": {"name": "国庆节调休", "holiday": False, "wage": 1},
        "2026-10-11": {"name": "国庆节调休", "holiday": False, "wage": 1},
    }
    if year == 2026:
        return builtin_2026
    return {}


def get_holidays(db: Session, year: int) -> Dict:
    """
    获取指定年份的所有节假日日期。
    返回 {date_obj: {"name": str, "holiday": bool, "wage": int}}
    """
    cache = db.query(HolidayCache).filter(HolidayCache.year == year).first()
    
    if cache is None:
        raw = fetch_holidays_holiday_cn(year)
        if raw is None:
            raw = fetch_holidays_timor(year)
        if raw is None:
            raw = get_builtin_holidays(year)
        
        cache = HolidayCache(year=year, data=raw)
        db.add(cache)
        db.commit()
    
    holiday_data = cache.data if isinstance(cache.data, dict) else {}
    result = {}
    for day_str, info in holiday_data.items():
        try:
            d = date.fromisoformat(day_str)
            result[d] = {
                "name": info.get("name", ""),
                "holiday": info.get("holiday", False),
                "wage": info.get("wage", 1),
            }
        except ValueError:
            continue
    return result


def is_holiday(holiday_dict: Dict, check_date: date) -> bool:
    """判断某天是否为节假日（holiday=true 且非调休上班）"""
    info = holiday_dict.get(check_date)
    if info is None:
        return False
    return info.get("holiday", False)


def is_workday(holiday_dict: Dict, check_date: date) -> bool:
    """判断某天是否为工作日（周一到周五且非节假日，或调休上班日）"""
    info = holiday_dict.get(check_date)
    if info is not None and not info.get("holiday", False):
        return True
    return check_date.weekday() < 5
