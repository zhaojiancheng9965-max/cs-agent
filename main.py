"""
FastAPI应用入口

创建应用实例、挂载路由、配置CORS、初始化数据库。
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings
from database.models import Base
from database.session import engine, SessionLocal
from database.init_db import load_seed_products
from api import chat, products, users, webhook

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# ============ 创建应用 ============

app = FastAPI(
    title="智能客服与私域导购系统",
    description="基于LLM的智能客服和导购推荐MVP系统",
    version="0.1.0",
)

# 配置CORS（MVP阶段允许所有源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载API路由
app.include_router(chat.router)
app.include_router(products.router)
app.include_router(users.router)
app.include_router(webhook.router)


# ============ 启动事件 ============

@app.on_event("startup")
async def startup_event():
    """应用启动时初始化数据库"""
    logger.info("正在初始化数据库...")
    try:
        # 创建表
        Base.metadata.create_all(engine)

        # 导入种子数据
        db = SessionLocal()
        try:
            count = load_seed_products(db)
            logger.info(f"数据库初始化完成，种子产品数据: {count} 条")
        except Exception as e:
            logger.warning(f"种子数据导入失败（可能已存在）: {e}")
        finally:
            db.close()

        logger.info("✅ 系统启动完成")
    except Exception as e:
        logger.error(f"❌ 数据库初始化失败: {e}")


# ============ 健康检查 ============

@app.get("/health")
async def health_check():
    """健康检查端点"""
    return {
        "status": "healthy",
        "version": "0.1.0",
        "model": settings.LLM_MODEL,
    }


# ============ 挂载静态文件 ============

import os

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.isdir(static_dir):
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
else:
    logger.warning(f"静态文件目录不存在: {static_dir}")


# ============ 启动命令 ============

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.APP_DEBUG,
    )
