import os
from dataclasses import dataclass
from typing import List, Tuple

@dataclass
class AppConfig:
    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # 认证配置
    ADMIN_PASSWORD: str = os.getenv("DUTY_PASSWORD", "admin123")
    SESSION_SECRET: str = os.getenv("DUTY_SECRET", "duty-scheduler-secret-key-change-in-production")
    
    # 数据库
    DATABASE_URL: str = "sqlite:///./duty_scheduler.db"
    
    # 节假日 API
    HOLIDAY_API_URL: str = "https://timor.tech/api/holiday/year/{year}"
    
    # 默认人员配置
    # 审核人员（轮周顺序）
    DEFAULT_AUDITORS: List[str] = None
    # 预报人员池
    DEFAULT_FORECASTERS: List[str] = None
    # 节假日值班顺序
    DEFAULT_HOLIDAY_ORDER: List[str] = None
    
    def __post_init__(self):
        if self.DEFAULT_AUDITORS is None:
            self.DEFAULT_AUDITORS = ["王茜", "孙焱婧", "李跃武"]
        if self.DEFAULT_FORECASTERS is None:
            self.DEFAULT_FORECASTERS = [
                "于光远", "陈沁晨", "肖宇", "林燕芬",
                "王晓浩", "雷亚莉", "审核客串", "审核客串"
            ]
        if self.DEFAULT_HOLIDAY_ORDER is None:
            self.DEFAULT_HOLIDAY_ORDER = [
                "王茜", "孙焱婧", "李跃武", "于光远", "陈沁晨",
                "肖宇", "林燕芬", "王晓浩", "雷亚莉"
            ]

config = AppConfig()
