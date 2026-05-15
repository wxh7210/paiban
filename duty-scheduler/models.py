from sqlalchemy import Column, Integer, String, Boolean, Date, DateTime, JSON, create_engine
from sqlalchemy.sql import func
from database import Base

class Person(Base):
    __tablename__ = "persons"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False)
    role = Column(String(20), default="both")  # auditor, forecaster, both
    is_active = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class ScheduleRecord(Base):
    __tablename__ = "schedule_records"
    
    id = Column(Integer, primary_key=True, index=True)
    date = Column(Date, nullable=False, index=True)
    main_duty = Column(String(50), nullable=False)
    deputy_duty = Column(String(50), nullable=False)
    auditor = Column(String(50), nullable=False)
    is_holiday = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class HolidayCache(Base):
    __tablename__ = "holiday_cache"
    
    year = Column(Integer, primary_key=True)
    data = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class ScheduleState(Base):
    __tablename__ = "schedule_state"
    
    id = Column(Integer, primary_key=True)
    last_date = Column(Date, nullable=True)
    last_deputy = Column(String(50), nullable=True)
    holiday_index = Column(Integer, default=0)
    auditor_week_start = Column(Date, nullable=True)
    # 记录每个审核人员轮换的基准日期
    auditor_base_date = Column(Date, nullable=True)
    # 主班序列相关状态
    main_seq_index = Column(Integer, default=0)
    weekend_seq_index = Column(Integer, default=0)
    main_sequence = Column(String(500), nullable=True)  # JSON字符串存储主班序列
