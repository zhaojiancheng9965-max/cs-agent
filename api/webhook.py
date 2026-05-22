"""
Webhook接入模块

处理外部平台（微信、小程序等）的消息推送。
MVP阶段先记录日志，预留完整接入能力。
"""

import hashlib
import hmac
import json
import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Header
from pydantic import BaseModel, Field

from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/webhook", tags=["webhook"])


# ============ 请求模型 ============

class WechatMessage(BaseModel):
    """微信消息体"""
    FromUserName: str = Field(..., description="发送者OpenID")
    ToUserName: str = Field(..., description="接收者ID")
    MsgType: str = Field(default="text", description="消息类型")
    Content: str = Field(default="", description="消息内容")
    CreateTime: int = Field(default_factory=lambda: int(time.time()), description="消息创建时间")
    MsgId: str = Field(default="", description="消息ID")


class MiniappMessage(BaseModel):
    """小程序消息体"""
    open_id: str = Field(..., description="用户OpenID")
    message: str = Field(..., description="消息内容")
    session_key: str = Field(default="", description="会话密钥")
    page: str = Field(default="", description="来源页面")


# ============ 工具函数 ============

def verify_webhook_signature(body: bytes, signature: str, timestamp: str) -> bool:
    """
    验证Webhook签名

    使用HMAC-SHA256算法，以WEBHOOK_SECRET为密钥，
    对 timestamp + body 进行签名验证。

    Args:
        body: 请求体原始字节
        signature: 请求中的签名
        timestamp: 请求中的时间戳

    Returns:
        签名是否有效
    """
    if not settings.WEBHOOK_SECRET or settings.WEBHOOK_SECRET == "your-webhook-secret":
        # 未配置密钥时跳过验证（MVP阶段）
        logger.warning("Webhook签名验证：未配置密钥，跳过验证")
        return True

    message = timestamp.encode() + body
    expected = hmac.new(
        settings.WEBHOOK_SECRET.encode(),
        message,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected, signature)


# ============ API端点 ============

@router.post("/wechat")
async def wechat_webhook(request: Request):
    """
    微信消息接入Webhook

    接收微信服务器推送的消息，验证签名后处理。
    MVP阶段记录日志并返回成功响应。
    """
    # 获取请求头和请求体
    body = await request.body()
    timestamp = request.headers.get("X-Timestamp", "")
    signature = request.headers.get("X-Signature", "")

    # 验证签名
    if not verify_webhook_signature(body, signature, timestamp):
        logger.warning("微信Webhook签名验证失败")
        raise HTTPException(status_code=401, detail="签名验证失败")

    # 解析消息
    try:
        body_json = json.loads(body)
        message = WechatMessage(**body_json) if "FromUserName" in body_json else None

        if message:
            logger.info(
                f"收到微信消息: from={message.FromUserName}, "
                f"type={message.MsgType}, content={message.Content[:100]}"
            )
        else:
            logger.info(f"收到微信Webhook: {json.dumps(body_json, ensure_ascii=False)[:200]}")
    except json.JSONDecodeError:
        logger.warning(f"微信Webhook请求体解析失败: {body[:200]}")
        raise HTTPException(status_code=400, detail="无效的请求体")

    # MVP阶段：记录日志，不做实际处理
    # TODO: 后续对接微信消息处理流程
    logger.info("微信消息已记录（MVP阶段暂不处理）")

    return {"status": "ok", "message": "消息已接收"}


@router.post("/miniapp")
async def miniapp_webhook(request: Request):
    """
    小程序消息接入Webhook

    接收小程序前端推送的用户消息。
    MVP阶段记录日志并返回成功响应。
    """
    body = await request.body()
    timestamp = request.headers.get("X-Timestamp", "")
    signature = request.headers.get("X-Signature", "")

    # 验证签名
    if not verify_webhook_signature(body, signature, timestamp):
        logger.warning("小程序Webhook签名验证失败")
        raise HTTPException(status_code=401, detail="签名验证失败")

    # 解析消息
    try:
        body_json = json.loads(body)
        message = MiniappMessage(**body_json)

        logger.info(
            f"收到小程序消息: open_id={message.open_id}, "
            f"content={message.message[:100]}, page={message.page}"
        )
    except (json.JSONDecodeError, Exception) as e:
        logger.warning(f"小程序Webhook请求体解析失败: {e}")
        raise HTTPException(status_code=400, detail="无效的请求体")

    # MVP阶段：记录日志，不做实际处理
    logger.info("小程序消息已记录（MVP阶段暂不处理）")

    return {"status": "ok", "message": "消息已接收"}


@router.get("/wechat")
async def wechat_verify(
    signature: str = "",
    timestamp: str = "",
    nonce: str = "",
    echostr: str = "",
):
    """
    微信服务器验证接口

    微信服务器配置时会发送GET请求验证接口有效性。
    """
    logger.info(f"微信服务器验证请求: signature={signature}, timestamp={timestamp}, nonce={nonce}")

    # MVP阶段：简单验证，直接返回echostr
    if echostr:
        return int(echostr)

    return {"status": "ok"}
