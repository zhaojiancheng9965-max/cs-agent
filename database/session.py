"""
数据库会话管理模块

提供数据库引擎、会话工厂和依赖注入函数。
"""

import os
import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from config import settings

logger = logging.getLogger(__name__)

# 确保数据目录存在
db_dir = os.path.dirname(settings.DB_PATH)
if db_dir:
    os.makedirs(db_dir, exist_ok=True)

# 创建引擎
engine = create_engine(f"sqlite:///{settings.DB_PATH}", echo=False)

# 创建会话工厂
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """
    数据库会话依赖注入生成器

    用于FastAPI的Depends机制，自动管理会话生命周期。

    Yields:
        Session: SQLAlchemy数据库会话
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
