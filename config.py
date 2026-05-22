"""
配置管理模块

从环境变量读取应用配置，提供合理的默认值。
使用 pydantic-settings 进行类型安全的配置管理。
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """应用配置类，从 .env 文件和环境变量读取配置"""

    # LLM 相关配置
    LLM_API_KEY: str = Field(default="sk-placeholder", description="LLM API密钥")
    LLM_BASE_URL: str = Field(default="https://api.openai.com/v1", description="LLM API基础URL")
    LLM_MODEL: str = Field(default="gpt-3.5-turbo", description="LLM模型名称")
    LLM_TEMPERATURE: float = Field(default=0.7, description="LLM温度参数")
    LLM_MAX_TOKENS: int = Field(default=2048, description="LLM最大输出token数")
    LLM_TIMEOUT: int = Field(default=30, description="LLM请求超时时间（秒）")
    LLM_MAX_RETRIES: int = Field(default=2, description="LLM请求最大重试次数")

    # 数据库配置
    DB_PATH: str = Field(default="./data/cs_agent.db", description="SQLite数据库路径")

    # 应用配置
    APP_HOST: str = Field(default="0.0.0.0", description="应用监听地址")
    APP_PORT: int = Field(default=8000, description="应用监听端口")
    APP_DEBUG: bool = Field(default=True, description="调试模式")

    # Webhook配置
    WEBHOOK_SECRET: str = Field(default="your-webhook-secret", description="Webhook验证密钥")

    # 对话配置
    CONVERSATION_HISTORY_LIMIT: int = Field(default=20, description="对话历史保留条数")
    INTENT_CONFIDENCE_THRESHOLD: float = Field(default=0.6, description="意图识别置信度阈值")

    # 产品推荐配置
    RECOMMENDATION_LIMIT: int = Field(default=3, description="推荐产品数量上限")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


# 全局配置实例
settings = Settings()
