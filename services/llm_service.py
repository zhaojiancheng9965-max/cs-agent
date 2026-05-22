"""
LLM服务封装模块

支持OpenAI兼容API协议，可接入MiMo Pro、DeepSeek、OpenAI等模型。
提供同步/流式调用、对话历史注入、超时重试、token统计等功能。
"""

import logging
import time
from typing import AsyncGenerator, Optional

from openai import AsyncOpenAI

from config import settings

logger = logging.getLogger(__name__)


class TokenUsage:
    """Token使用量统计"""

    def __init__(self):
        self.total_prompt_tokens: int = 0
        self.total_completion_tokens: int = 0
        self.total_requests: int = 0

    def record(self, prompt_tokens: int = 0, completion_tokens: int = 0) -> None:
        """记录一次请求的token使用量"""
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self.total_requests += 1

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "total_requests": self.total_requests,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_prompt_tokens + self.total_completion_tokens,
        }

    def reset(self) -> None:
        """重置统计"""
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_requests = 0


# 全局token统计实例
token_usage = TokenUsage()


class LLMService:
    """
    LLM服务封装

    支持OpenAI兼容协议，提供对话补全和流式输出功能。
    """

    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.LLM_API_KEY,
            base_url=settings.LLM_BASE_URL,
            timeout=settings.LLM_TIMEOUT,
            max_retries=settings.LLM_MAX_RETRIES,
        )
        self.model = settings.LLM_MODEL
        self.temperature = settings.LLM_TEMPERATURE
        self.max_tokens = settings.LLM_MAX_TOKENS

    async def chat_completion(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        同步对话补全

        Args:
            messages: 对话消息列表，格式 [{"role": "user"/"assistant", "content": "..."}]
            system_prompt: 系统提示词（会插入到消息列表最前面）
            temperature: 温度参数，默认使用配置值
            max_tokens: 最大输出token数，默认使用配置值

        Returns:
            模型回复文本
        """
        full_messages = self._build_messages(messages, system_prompt)

        start_time = time.time()
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=full_messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
            )

            # 统计token使用量
            if response.usage:
                token_usage.record(
                    prompt_tokens=response.usage.prompt_tokens or 0,
                    completion_tokens=response.usage.completion_tokens or 0,
                )

            elapsed = time.time() - start_time
            logger.info(
                f"LLM请求完成, 模型={self.model}, "
                f"耗时={elapsed:.2f}s, "
                f"token={response.usage.total_tokens if response.usage else 'N/A'}"
            )

            content = response.choices[0].message.content or ""
            return content.strip()

        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"LLM请求失败, 耗时={elapsed:.2f}s, 错误={e}")
            raise LLMServiceError(f"LLM服务调用失败: {e}") from e

    async def chat_completion_stream(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> AsyncGenerator[str, None]:
        """
        流式对话补全

        Args:
            messages: 对话消息列表
            system_prompt: 系统提示词
            temperature: 温度参数
            max_tokens: 最大输出token数

        Yields:
            逐个输出的文本片段
        """
        full_messages = self._build_messages(messages, system_prompt)

        start_time = time.time()
        try:
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=full_messages,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
                stream=True,
            )

            total_content = ""
            chunk_count = 0

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    total_content += content
                    chunk_count += 1
                    yield content

                # 检查是否结束
                if chunk.choices and chunk.choices[0].finish_reason == "stop":
                    break

            elapsed = time.time() - start_time
            logger.info(
                f"LLM流式请求完成, 模型={self.model}, "
                f"耗时={elapsed:.2f}s, 分块数={chunk_count}"
            )

        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"LLM流式请求失败, 耗时={elapsed:.2f}s, 错误={e}")
            raise LLMServiceError(f"LLM流式服务调用失败: {e}") from e

    def _build_messages(
        self,
        messages: list[dict],
        system_prompt: Optional[str] = None,
    ) -> list[dict]:
        """
        构建完整的消息列表

        如果提供了system_prompt，将其插入到消息列表最前面。
        """
        full_messages = []
        if system_prompt:
            full_messages.append({"role": "system", "content": system_prompt})
        full_messages.extend(messages)
        return full_messages

    def get_usage_stats(self) -> dict:
        """获取token使用统计"""
        return token_usage.get_stats()


class LLMServiceError(Exception):
    """LLM服务异常"""
    pass


# 全局LLM服务实例
llm_service = LLMService()
